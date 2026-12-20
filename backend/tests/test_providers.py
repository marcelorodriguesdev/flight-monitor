"""Providers com respostas mockadas + orquestrador (paralelo, retry, timeout, bloqueio)."""

import asyncio
from datetime import date, datetime

import httpx
import pytest
import respx

from app.providers.amadeus import AmadeusProvider
from app.providers.base import (
    FlightProvider,
    Offer,
    ProviderUnavailable,
    SearchQuery,
    parse_iso_duration,
)
from app.providers.demo import DemoProvider
from app.services.orchestrator import run_search

Q = SearchQuery(
    origin="GRU",
    destination="LIS",
    departure_date=date(2027, 3, 10),
    return_date=date(2027, 3, 20),
    adults=2,
)

AMADEUS_PAYLOAD = {
    "data": [
        {
            "itineraries": [
                {
                    "duration": "PT12H30M",
                    "segments": [
                        {
                            "departure": {"iataCode": "GRU", "at": "2027-03-10T22:00:00"},
                            "arrival": {"iataCode": "MAD", "at": "2027-03-11T12:00:00"},
                            "carrierCode": "IB",
                            "number": "6824",
                        },
                        {
                            "departure": {"iataCode": "MAD", "at": "2027-03-11T13:30:00"},
                            "arrival": {"iataCode": "LIS", "at": "2027-03-11T13:30:00"},
                            "carrierCode": "IB",
                            "number": "3104",
                        },
                    ],
                }
            ],
            "price": {"grandTotal": "1234.50", "currency": "EUR"},
            "validatingAirlineCodes": ["IB"],
            "travelerPricings": [
                {
                    "fareDetailsBySegment": [
                        {"includedCheckedBags": {"quantity": 1}, "brandedFare": "BASIC"}
                    ]
                }
            ],
        },
        {
            "itineraries": [
                {
                    "duration": "PT10H5M",
                    "segments": [
                        {
                            "departure": {"iataCode": "GRU", "at": "2027-03-10T17:00:00"},
                            "arrival": {"iataCode": "LIS", "at": "2027-03-11T07:05:00"},
                            "carrierCode": "TP",
                            "number": "88",
                        },
                    ],
                }
            ],
            "price": {"grandTotal": "1500.00", "currency": "EUR"},
            "validatingAirlineCodes": ["TP"],
            "travelerPricings": [
                {"fareDetailsBySegment": [{"includedCheckedBags": {"quantity": 0}}]}
            ],
        },
    ],
    "dictionaries": {"carriers": {"IB": "IBERIA", "TP": "TAP PORTUGAL"}},
}


def test_parse_iso_duration() -> None:
    assert parse_iso_duration("PT2H35M") == 155
    assert parse_iso_duration("P1DT1H") == 1500
    assert parse_iso_duration("garbage") == 0


@respx.mock
async def test_amadeus_search_parses_offers(monkeypatch: pytest.MonkeyPatch) -> None:
    respx.post("https://test.api.amadeus.com/v1/security/oauth2/token").mock(
        return_value=httpx.Response(200, json={"access_token": "tok", "expires_in": 1799})
    )
    route = respx.get("https://test.api.amadeus.com/v2/shopping/flight-offers").mock(
        return_value=httpx.Response(200, json=AMADEUS_PAYLOAD)
    )

    p = AmadeusProvider()
    p._id, p._secret = "id", "secret"
    offers = await p.search(Q)
    await p.aclose()

    assert route.called
    params = route.calls.last.request.url.params
    assert params["originLocationCode"] == "GRU" and params["returnDate"] == "2027-03-20"
    assert route.calls.last.request.headers["Authorization"] == "Bearer tok"
    assert len(offers) == 2
    first = offers[0]
    assert first.price_total == 1234.5 and first.currency == "EUR"
    assert first.airline == "Iberia" and first.flight_number == "IB6824 / IB3104"
    assert first.stops == 1 and first.connections == ["MAD"]
    assert first.duration_minutes == 750
    assert first.baggage_included is True
    assert offers[1].baggage_included is False and offers[1].stops == 0


async def test_amadeus_respects_max_stops() -> None:
    p = AmadeusProvider()
    offers = p.parse(AMADEUS_PAYLOAD, Q.model_copy(update={"max_stops": 0}))
    assert [o.stops for o in offers] == [0]


async def test_amadeus_not_configured_status() -> None:
    p = AmadeusProvider()
    p._id = p._secret = None
    [res] = await run_search([Q], [p])
    assert res.status == "not_configured"


async def test_demo_is_deterministic() -> None:
    t = datetime(2026, 12, 1, 9)
    a = await DemoProvider(now=t).search(Q)
    b = await DemoProvider(now=t).search(Q)
    assert [o.price_total for o in a] == [o.price_total for o in b]
    assert all(o.source.startswith("demo:") for o in a)
    assert all(
        o.deeplink and o.deeplink.startswith("https://www.google.com/travel/flights") for o in a
    )


# ---------- Orquestrador ----------


def _offer(src: str) -> Offer:
    return Offer(
        source=src,
        price_total=100,
        currency="BRL",
        airline="X",
        departure_at=datetime(2027, 3, 10, 8),
        arrival_at=datetime(2027, 3, 10, 10),
        duration_minutes=120,
        departure_date=Q.departure_date,
    )


class Good(FlightProvider):
    name = "good"
    label = "Good"

    def is_configured(self) -> bool:
        return True

    async def search(self, query: SearchQuery) -> list[Offer]:
        return [_offer(self.name)]


class Broken(Good):
    name = "broken"

    def __init__(self) -> None:
        self.calls = 0

    async def search(self, query: SearchQuery) -> list[Offer]:
        self.calls += 1
        raise RuntimeError("boom")


class Flaky(Good):
    name = "flaky"

    def __init__(self) -> None:
        self.calls = 0

    async def search(self, query: SearchQuery) -> list[Offer]:
        self.calls += 1
        if self.calls < 2:
            raise httpx.ConnectError("temporário")
        return [_offer(self.name)]


class Slow(Good):
    name = "slow"

    async def search(self, query: SearchQuery) -> list[Offer]:
        await asyncio.sleep(5)
        return []


class Blocked(Good):
    name = "blocked"

    def __init__(self) -> None:
        self.calls = 0

    async def search(self, query: SearchQuery) -> list[Offer]:
        self.calls += 1
        raise ProviderUnavailable("robots.txt proíbe")


async def test_one_failure_does_not_break_search(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "provider_timeout_s", 0.2)
    broken, flaky, blocked = Broken(), Flaky(), Blocked()
    results = {
        r.name: r
        for r in await run_search(
            [Q, Q.model_copy(update={"departure_date": date(2027, 3, 11)})],
            [Good(), broken, flaky, Slow(), blocked],
        )
    }

    assert results["good"].status == "ok" and len(results["good"].offers) == 2
    assert results["broken"].status == "error" and "boom" in (results["broken"].error or "")
    assert broken.calls == 2 * 3  # 2 datas x (1 tentativa + 2 retries)
    assert results["flaky"].status == "ok" and len(results["flaky"].offers) == 2
    assert results["slow"].status == "error" and "timeout" in (results["slow"].error or "")
    assert results["blocked"].status == "blocked" and blocked.calls == 1  # não insiste
