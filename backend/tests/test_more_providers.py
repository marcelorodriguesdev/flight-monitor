"""SerpAPI, Kiwi, Duffel (respostas mockadas) e regras do scraper."""

from datetime import date

import httpx
import pytest
import respx
from pydantic import SecretStr

from app.config import get_settings
from app.providers.base import ProviderUnavailable, SearchQuery
from app.providers.duffel import DuffelProvider
from app.providers.kiwi import KiwiProvider
from app.providers.scraper import POLICY, ScraperProvider, looks_blocked, parse_card_text
from app.providers.serpapi import SerpApiProvider
from app.services.orchestrator import run_search

Q = SearchQuery(
    origin="GRU",
    destination="REC",
    departure_date=date(2027, 3, 10),
    return_date=date(2027, 3, 17),
    adults=2,
)

SERP = {
    "search_metadata": {"google_flights_url": "https://www.google.com/travel/flights?x=1"},
    "search_parameters": {"currency": "BRL"},
    "best_flights": [
        {
            "flights": [
                {
                    "departure_airport": {"id": "GRU", "time": "2027-03-10 06:00"},
                    "arrival_airport": {"id": "BSB", "time": "2027-03-10 07:40"},
                    "duration": 100,
                    "airline": "LATAM",
                    "flight_number": "LA 3400",
                },
                {
                    "departure_airport": {"id": "BSB", "time": "2027-03-10 09:00"},
                    "arrival_airport": {"id": "REC", "time": "2027-03-10 11:30"},
                    "duration": 150,
                    "airline": "LATAM",
                    "flight_number": "LA 3555",
                },
            ],
            "layovers": [{"id": "BSB", "duration": 80}],
            "total_duration": 330,
            "price": 2480,
            "extensions": ["Checked baggage for a fee"],
        }
    ],
    "other_flights": [
        {
            "flights": [
                {
                    "departure_airport": {"id": "GRU", "time": "2027-03-10 23:00"},
                    "arrival_airport": {"id": "REC", "time": "2027-03-11 02:10"},
                    "duration": 190,
                    "airline": "GOL",
                    "flight_number": "G3 1000",
                }
            ],
            "total_duration": 190,
            "price": 2600,
        }
    ],
}

KIWI = {
    "currency": "USD",
    "data": [
        {
            "price": 450.5,
            "deep_link": "https://www.kiwi.com/deep?x",
            "duration": {"departure": 12600},
            "bags_price": {"1": 0},
            "route": [
                {
                    "flyFrom": "GRU",
                    "flyTo": "REC",
                    "airline": "AD",
                    "flight_no": 4050,
                    "return": 0,
                    "local_departure": "2027-03-10T08:00:00.000Z",
                    "local_arrival": "2027-03-10T11:30:00.000Z",
                },
                {
                    "flyFrom": "REC",
                    "flyTo": "GRU",
                    "airline": "AD",
                    "flight_no": 4051,
                    "return": 1,
                    "local_departure": "2027-03-17T12:00:00.000Z",
                    "local_arrival": "2027-03-17T15:30:00.000Z",
                },
            ],
        }
    ],
}

DUFFEL = {
    "data": {
        "offers": [
            {
                "total_amount": "512.30",
                "total_currency": "EUR",
                "owner": {"name": "TAP Air Portugal"},
                "conditions": {
                    "change_before_departure": {
                        "allowed": True,
                        "penalty_amount": "50.00",
                        "penalty_currency": "EUR",
                    },
                    "refund_before_departure": {"allowed": False},
                },
                "slices": [
                    {
                        "duration": "PT9H30M",
                        "segments": [
                            {
                                "departing_at": "2027-03-10T22:00:00",
                                "arriving_at": "2027-03-11T07:30:00",
                                "origin": {"iata_code": "GRU"},
                                "destination": {"iata_code": "REC"},
                                "marketing_carrier": {"iata_code": "TP"},
                                "marketing_carrier_flight_number": "88",
                                "passengers": [{"baggages": [{"type": "checked", "quantity": 1}]}],
                            }
                        ],
                    }
                ],
            }
        ]
    }
}


@pytest.fixture
def keys(monkeypatch: pytest.MonkeyPatch) -> None:
    s = get_settings()
    monkeypatch.setattr(s, "serpapi_api_key", SecretStr("serp"))
    monkeypatch.setattr(s, "kiwi_api_key", SecretStr("kiwi"))
    monkeypatch.setattr(s, "duffel_access_token", SecretStr("duffel_test_x"))


@respx.mock
async def test_serpapi(keys: None) -> None:
    route = respx.get("https://serpapi.com/search.json").mock(
        return_value=httpx.Response(200, json=SERP)
    )
    p = SerpApiProvider()
    offers = await p.search(Q)
    await p.aclose()
    params = route.calls.last.request.url.params
    assert params["engine"] == "google_flights" and params["type"] == "1"
    assert params["api_key"] == "serp" and params["return_date"] == "2027-03-17"
    assert [o.price_total for o in offers] == [2480, 2600]
    a = offers[0]
    assert a.stops == 1 and a.connections == ["BSB"] and a.duration_minutes == 330
    assert a.flight_number == "LA 3400 / LA 3555" and a.baggage_included is False
    assert a.deeplink == "https://www.google.com/travel/flights?x=1"
    assert offers[1].arrival_at.day == 11


async def test_serpapi_max_stops() -> None:
    offers = SerpApiProvider().parse(SERP, Q.model_copy(update={"max_stops": 0}))
    assert [o.airline for o in offers] == ["GOL"]


@respx.mock
async def test_kiwi(keys: None) -> None:
    route = respx.get("https://api.tequila.kiwi.com/v2/search").mock(
        return_value=httpx.Response(200, json=KIWI)
    )
    p = KiwiProvider()
    [o] = await p.search(Q)
    await p.aclose()
    req = route.calls.last.request
    assert req.headers["apikey"] == "kiwi"
    assert (
        req.url.params["date_from"] == "10/03/2027" and req.url.params["return_to"] == "17/03/2027"
    )
    assert o.currency == "USD" and o.price_total == 450.5
    assert o.flight_number == "AD4050" and o.stops == 0 and o.duration_minutes == 210
    assert o.baggage_included is True and o.deeplink and "kiwi.com" in o.deeplink


@respx.mock
async def test_duffel(keys: None) -> None:
    route = respx.post("https://api.duffel.com/air/offer_requests").mock(
        return_value=httpx.Response(201, json=DUFFEL)
    )
    p = DuffelProvider()
    [o] = await p.search(Q)
    await p.aclose()
    body = route.calls.last.request.read().decode()
    assert '"passengers":[{"type":"adult"},{"type":"adult"}]' in body.replace(" ", "")
    assert route.calls.last.request.headers["Duffel-Version"] == "v2"
    assert o.price_total == 512.3 and o.currency == "EUR" and o.airline == "TAP Air Portugal"
    assert o.duration_minutes == 570 and o.baggage_included is True
    assert o.fare_conditions == "Remarcação com taxa de EUR 50.00; Sem reembolso"


@respx.mock
async def test_invalid_key_marks_blocked(keys: None) -> None:
    respx.get("https://api.tequila.kiwi.com/v2/search").mock(return_value=httpx.Response(403))
    [res] = await run_search([Q], [KiwiProvider()])
    assert res.status == "blocked" and "acesso negado" in (res.error or "")


# ---------- Scraper ----------


def test_detects_captcha() -> None:
    assert looks_blocked("<div id='px-captcha'></div>")
    assert looks_blocked("Our systems have detected unusual traffic")
    assert not looks_blocked("<div>Resultados: R$ 1.234</div>")


def test_parse_card_text() -> None:
    text = "LATAM\n06:15 – 09:40\n3h 25min\n1 escala BSB\nR$ 1.234,56 por pessoa"
    o = parse_card_text(text, "LATAM", Q, "scraper:kayak", "https://x")
    assert o is not None
    assert o.price_total == pytest.approx(2469.12)  # preço por pessoa x 2
    assert (o.departure_at.hour, o.arrival_at.minute) == (6, 40)
    assert o.duration_minutes == 205 and o.stops == 1
    assert parse_card_text("sem preço 10:00 12:00", None, Q, "s", "u") is None


@respx.mock
async def test_scraper_respects_robots(monkeypatch: pytest.MonkeyPatch) -> None:
    s = get_settings()
    monkeypatch.setattr(s, "enable_scraping", True)
    monkeypatch.setattr(s, "scraping_sites", "kayak,momondo")
    POLICY.robots.clear()
    respx.get("https://www.kayak.com.br/robots.txt").mock(
        return_value=httpx.Response(200, text="User-agent: *\nDisallow: /flights\n")
    )
    respx.get("https://www.momondo.com.br/robots.txt").mock(
        return_value=httpx.Response(200, text="User-agent: *\nDisallow: /flight-search/\n")
    )

    p = ScraperProvider()

    async def must_not_scrape(*_: object) -> list[object]:
        raise AssertionError("não deveria abrir o navegador")

    monkeypatch.setattr(p, "_scrape", must_not_scrape)
    with pytest.raises(ProviderUnavailable, match=r"robots\.txt"):
        await p.search(Q)
    assert p.site_status == {
        "kayak": "bloqueado pelo robots.txt",
        "momondo": "bloqueado pelo robots.txt",
    }


async def test_scraper_off_by_default() -> None:
    assert not ScraperProvider().is_configured()
