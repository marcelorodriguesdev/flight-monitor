"""Fallback por scraping com Playwright — EXPERIMENTAL e desligado por padrão.

Regras (não negociáveis):
* Antes de abrir qualquer URL, consulta o robots.txt do site com o nosso User-Agent.
  Se não for permitido, o site é marcado como "bloqueado" e ignorado.
* User-Agent honesto (SCRAPING_USER_AGENT), sem rotação de proxies nem fingerprint falso.
* Rate limit por domínio (SCRAPING_MIN_INTERVAL_S) e cache de resultados (SCRAPING_CACHE_TTL_S).
* CAPTCHA, 403 ou 429 => o site fica indisponível por algumas horas. Nunca tentamos burlar.
* Respeite também os Termos de Uso de cada site: muitos proíbem coleta automatizada mesmo
  quando o robots.txt permite. Habilite só sites cujos termos você verificou.

Os seletores dos sites mudam com frequência; trate os parsers como ponto de partida.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from app.config import get_settings
from app.logging_setup import get_logger
from app.providers.base import (
    FlightProvider,
    Offer,
    ProviderUnavailable,
    SearchQuery,
    register_provider,
)

log = get_logger(__name__)

BLOCK_MARKERS = (
    "captcha",
    "are you a robot",
    "unusual traffic",
    "access denied",
    "verify you are human",
    "px-captcha",
    "cf-challenge",
)
PRICE_RE = re.compile(r"R\$\s?([\d.]+(?:,\d{2})?)")
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
DURATION_RE = re.compile(r"(\d{1,2})\s?h(?:\s?(\d{1,2})\s?(?:min|m))?", re.I)
STOPS_RE = re.compile(r"(\d)\s+(?:escala|parada|stop)", re.I)


@dataclass(frozen=True)
class Site:
    name: str
    label: str
    card_selector: str
    airline_selector: str | None

    def url(self, q: SearchQuery) -> str:
        d, r = q.departure_date.isoformat(), q.return_date.isoformat() if q.return_date else None
        o, t = q.origin, q.destination
        match self.name:
            case "kayak":
                return f"https://www.kayak.com.br/flights/{o}-{t}/{d}{'/' + r if r else ''}?sort=price_a"
            case "momondo":
                return f"https://www.momondo.com.br/flight-search/{o}-{t}/{d}{'/' + r if r else ''}?sort=price_a"
            case "skyscanner":
                dd = q.departure_date.strftime("%y%m%d")
                rr = q.return_date.strftime("%y%m%d") if q.return_date else ""
                return f"https://www.skyscanner.com.br/transporte/passagens-aereas/{o.lower()}/{t.lower()}/{dd}/{rr}"
            case "decolar":
                kind = "roundtrip" if r else "oneway"
                return (
                    f"https://www.decolar.com/shop/flights/results/{kind}/{o}/{t}/{d}/"
                    f"{r + '/' if r else ''}{q.adults}/0/0"
                )
            case "maxmilhas":
                return f"https://www.maxmilhas.com.br/busca-passagens-aereas/{'RT' if r else 'OW'}/{o}/{t}/{d}/{r or ''}/{q.adults}/0/0/EC"
            case _:
                raise ValueError(self.name)


SITES: dict[str, Site] = {
    s.name: s
    for s in [
        Site("kayak", "Kayak", "div.nrc6", "div.c_cgF"),
        Site("momondo", "Momondo", "div.nrc6", "div.c_cgF"),
        Site("skyscanner", "Skyscanner", "div[class*='FlightsTicket_container']", None),
        Site("decolar", "Decolar", "cluster", "span.airline-name"),
        Site("maxmilhas", "MaxMilhas", "[data-testid='flight-card']", None),
    ]
}


def looks_blocked(html: str) -> bool:
    low = html.lower()
    return any(m in low for m in BLOCK_MARKERS)


def _price(text: str) -> float | None:
    m = PRICE_RE.search(text)
    if not m:
        return None
    return float(m.group(1).replace(".", "").replace(",", "."))


def parse_card_text(
    text: str, airline: str | None, q: SearchQuery, source: str, url: str
) -> Offer | None:
    """Extrai uma oferta do texto de um card de resultado (heurística por regex)."""
    price = _price(text)
    times = TIME_RE.findall(text)
    if price is None or len(times) < 2:
        return None
    dep = datetime.combine(q.departure_date, datetime.min.time()).replace(
        hour=int(times[0][0]), minute=int(times[0][1])
    )
    arr = dep.replace(hour=int(times[1][0]), minute=int(times[1][1]))
    if arr <= dep:
        arr += timedelta(days=1)
    dm = DURATION_RE.search(text)
    duration = (
        (int(dm.group(1)) * 60 + int(dm.group(2) or 0))
        if dm
        else int((arr - dep).total_seconds() // 60)
    )
    sm = STOPS_RE.search(text)
    stops = int(sm.group(1)) if sm else 0  # "Direto"/sem menção => 0
    return Offer(
        source=source,
        price_total=price * (1 if "total" in text.lower() else q.adults),
        currency="BRL",
        adults=q.adults,
        airline=(airline or "Não informado").strip(),
        departure_at=dep,
        arrival_at=arr,
        duration_minutes=duration,
        stops=stops,
        cabin=q.cabin,
        deeplink=url,
        departure_date=q.departure_date,
        return_date=q.return_date,
    )


class _Policy:
    """Estado compartilhado entre execuções: robots.txt, rate limit, cache, bloqueios."""

    def __init__(self) -> None:
        self.robots: dict[str, tuple[RobotFileParser | None, float]] = {}
        self.last_hit: dict[str, float] = {}
        self.blocked_until: dict[str, float] = {}
        self.cache: dict[tuple[str, str], tuple[float, list[Offer]]] = {}
        self.lock = asyncio.Lock()

    async def allowed(self, url: str, ua: str, client: httpx.AsyncClient) -> bool:
        host = urlsplit(url).netloc
        parser, fetched = self.robots.get(host, (None, 0.0))
        if time.monotonic() - fetched > 86400 or host not in self.robots:
            parser = RobotFileParser()
            try:
                resp = await client.get(f"https://{host}/robots.txt", headers={"User-Agent": ua})
                if resp.status_code >= 500:
                    parser = None  # sem robots legível: por prudência, não acessar
                elif resp.status_code >= 400:
                    parser.parse([])  # 4xx: sem robots.txt => permitido pela convenção
                else:
                    parser.parse(resp.text.splitlines())
            except httpx.HTTPError:
                parser = None
            self.robots[host] = (parser, time.monotonic())
        return parser is not None and parser.can_fetch(ua, url)

    async def wait_turn(self, host: str, interval: float) -> None:
        async with self.lock:
            wait = self.last_hit.get(host, 0) + interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self.last_hit[host] = time.monotonic()


POLICY = _Policy()


@register_provider
class ScraperProvider(FlightProvider):
    name = "scraper"
    label = "Scraping (Playwright, experimental)"
    kind = "scraper"
    timeout_s = 600.0  # rate limit entre sites + carregamento de páginas

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client
        self.site_status: dict[str, str] = {}

    def sites(self) -> list[Site]:
        names = [s.strip() for s in get_settings().scraping_sites.split(",") if s.strip()]
        return [SITES[n] for n in names if n in SITES]

    def is_configured(self) -> bool:
        if not get_settings().enable_scraping:
            return False
        try:
            import playwright  # noqa: F401
        except ImportError:
            return False
        return True

    async def search(self, query: SearchQuery) -> list[Offer]:
        s = get_settings()
        ua = s.scraping_user_agent
        client = self._client or httpx.AsyncClient(timeout=10, follow_redirects=True)
        offers: list[Offer] = []
        try:
            for site in self.sites():
                url = site.url(query)
                host = urlsplit(url).netloc
                if POLICY.blocked_until.get(host, 0) > time.monotonic():
                    self.site_status[site.name] = "bloqueado (aguardando)"
                    continue
                if not await POLICY.allowed(url, ua, client):
                    self.site_status[site.name] = "bloqueado pelo robots.txt"
                    log.info("scraper_robots_disallow", site=site.name)
                    continue
                cache_key = (site.name, url)
                cached = POLICY.cache.get(cache_key)
                if cached and time.monotonic() - cached[0] < s.scraping_cache_ttl_s:
                    offers.extend(cached[1])
                    self.site_status[site.name] = "ok (cache)"
                    continue
                await POLICY.wait_turn(host, s.scraping_min_interval_s)
                try:
                    found = await self._scrape(site, url, query, ua)
                except ProviderUnavailable as exc:
                    POLICY.blocked_until[host] = time.monotonic() + 6 * 3600
                    self.site_status[site.name] = f"bloqueado: {exc}"
                    continue
                POLICY.cache[cache_key] = (time.monotonic(), found)
                self.site_status[site.name] = f"ok ({len(found)})"
                offers.extend(found)
        finally:
            if self._client is None:
                await client.aclose()
        if (
            not offers
            and self.site_status
            and all(v.startswith("bloqueado") for v in self.site_status.values())
        ):
            raise ProviderUnavailable("; ".join(f"{k}: {v}" for k, v in self.site_status.items()))
        return offers

    async def _scrape(self, site: Site, url: str, q: SearchQuery, ua: str) -> list[Offer]:
        from playwright.async_api import async_playwright

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            try:
                page = await browser.new_page(user_agent=ua, locale="pt-BR")
                resp = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if resp is not None and resp.status in (403, 429):
                    raise ProviderUnavailable(f"HTTP {resp.status}")
                await page.wait_for_timeout(6000)  # resultados carregam via JS
                if looks_blocked(await page.content()):
                    raise ProviderUnavailable("CAPTCHA/anti-bot detectado")
                cards = await page.query_selector_all(site.card_selector)
                out: list[Offer] = []
                for card in cards[:40]:
                    text = await card.inner_text()
                    airline = None
                    if site.airline_selector:
                        el = await card.query_selector(site.airline_selector)
                        airline = await el.inner_text() if el else None
                    offer = parse_card_text(text, airline, q, f"scraper:{site.name}", url)
                    if offer and (q.max_stops is None or offer.stops <= q.max_stops):
                        out.append(offer)
                return out
            finally:
                await browser.close()
