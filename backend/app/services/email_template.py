"""Conteúdo do alerta (assunto, texto e HTML) com preço, datas e link da oferta."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from html import escape
from pathlib import Path
from string import Template

from app.models import Offer, Route
from app.services.airports import airport_label

_TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "alert_email.html"
_WEEKDAYS = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")


@dataclass(frozen=True)
class AlertContent:
    subject: str
    text: str
    html: str


def brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _day(d: date) -> str:
    return f"{_WEEKDAYS[d.weekday()]}, {d:%d/%m/%Y}"


@lru_cache
def _template() -> Template:
    return Template(_TEMPLATE.read_text(encoding="utf-8"))


def _stops(n: int) -> str:
    return "direto" if n == 0 else f"{n} parada" if n == 1 else f"{n} paradas"


def render_alert(route: Route, offer: Offer, message: str, public_app_url: str) -> AlertContent:
    origin = offer.origin or route.origin
    title = route.name or f"{origin} → {route.destination}"
    price = brl(offer.price_total_brl)
    history_url = f"{public_app_url.rstrip('/')}/rotas/{route.id}"
    link = offer.deeplink or ""
    offer_url = link if link.startswith(("https://", "http://")) else history_url

    trip = "ida e volta" if offer.return_date else "somente ida"
    note = f"Total, {trip}, {route.adults} adulto{'s' if route.adults > 1 else ''}"
    if route.adults > 1:
        note += f" ({brl(offer.price_per_pax_brl)} por pessoa)"

    rows = [
        ("De", f"{airport_label(origin)} ({origin})"),
        ("Para", f"{airport_label(route.destination)} ({route.destination})"),
        ("Ida", _day(offer.departure_date)),
    ]
    if offer.return_date:
        days = (offer.return_date - offer.departure_date).days
        rows.append(("Volta", _day(offer.return_date)))
        rows.append(("Duração da viagem", f"{days} dia{'' if days == 1 else 's'}"))
    rows.append(("Voo", f"{offer.airline}, {_stops(offer.stops)}"))

    warning = (
        "Preço de demonstração: valor fictício, não é uma oferta real."
        if offer.source.startswith("demo")
        else ""
    )

    text = "\n".join(
        [
            message,
            "",
            f"Preço: {price}",
            note,
            *(f"{label}: {value}" for label, value in rows),
            *(["", warning] if warning else []),
            "",
            f"Ver oferta: {offer_url}",
            f"Histórico no painel: {history_url}",
        ]
    )
    html = _template().substitute(
        route_title=escape(title),
        message=escape(message),
        price=escape(price),
        price_note=escape(note),
        rows="\n".join(
            '<tr><td style="padding:8px 0;border-bottom:1px solid #e2e8f0;color:#475569">'
            f"{escape(label)}</td>"
            '<td align="right" style="padding:8px 0;border-bottom:1px solid #e2e8f0;'
            f'font-weight:bold">{escape(value)}</td></tr>'
            for label, value in rows
        ),
        warning=(
            '<tr><td style="padding:16px 24px 0"><div style="padding:10px 12px;background:#fef3c7;'
            f'color:#78350f;font-size:13px;border-radius:8px">{escape(warning)}</div></td></tr>'
            if warning
            else ""
        ),
        offer_url=escape(offer_url, quote=True),
        history_url=escape(history_url, quote=True),
    )
    # Cabeçalhos de e-mail não aceitam quebra de linha.
    subject = " ".join(f"✈️ {title}: {price}, ida {offer.departure_date:%d/%m}".split())
    return AlertContent(subject=subject, text=text, html=html)
