"""SerpAPI — engine google_flights (resultados do Google Flights via API paga).

Docs: https://serpapi.com/google-flights-api
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.config import get_settings
from app.providers.base import (
    HttpProvider,
    Offer,
    SearchQuery,
    raise_for_access,
    register_provider,
)

TRAVEL_CLASS = {"ECONOMY": 1, "PREMIUM_ECONOMY": 2, "BUSINESS": 3, "FIRST": 4}
# 0 = qualquer, 1 = só diretos, 2 = até 1 escala, 3 = até 2 escalas
STOPS = {0: 1, 1: 2, 2: 3}


@register_provider
class SerpApiProvider(HttpProvider):
    name = "serpapi"
    label = "Google Flights (SerpAPI)"

    def _key(self) -> str | None:
        k = get_settings().serpapi_api_key
        return k.get_secret_value() if k else None

    def is_configured(self) -> bool:
        return bool(self._key())

    async def search(self, query: SearchQuery) -> list[Offer]:
        params: dict[str, Any] = {
            "engine": "google_flights",
            "departure_id": query.origin,
            "arrival_id": query.destination,
            "outbound_date": query.departure_date.isoformat(),
            "type": 1 if query.return_date else 2,
            "adults": query.adults,
            "travel_class": TRAVEL_CLASS.get(query.cabin, 1),
            "stops": STOPS.get(query.max_stops, 0) if query.max_stops is not None else 0,
            "currency": query.currency,
            "hl": "pt",
            "gl": "br",
            "api_key": self._key(),
        }
        if query.return_date:
            params["return_date"] = query.return_date.isoformat()
        resp = await self.client.get(get_settings().serpapi_base_url, params=params)
        raise_for_access(resp.status_code, "SerpAPI")
        resp.raise_for_status()
        return self.parse(resp.json(), query)

    def parse(self, payload: dict[str, Any], query: SearchQuery) -> list[Offer]:
        link = payload.get("search_metadata", {}).get("google_flights_url")
        currency = payload.get("search_parameters", {}).get("currency", query.currency)
        offers: list[Offer] = []
        for item in [*payload.get("best_flights", []), *payload.get("other_flights", [])]:
            legs = item.get("flights") or []
            if not legs or "price" not in item:
                continue
            stops = len(legs) - 1
            if query.max_stops is not None and stops > query.max_stops:
                continue
            first, last = legs[0], legs[-1]
            airlines = list(dict.fromkeys(leg.get("airline", "?") for leg in legs))
            exts = " ".join(item.get("extensions", []) + first.get("extensions", [])).lower()
            bags: bool | None = None
            if "checked bag" in exts or "bagagem despachada" in exts:
                bags = not ("fee" in exts or "taxa" in exts)
            offers.append(
                Offer(
                    source=self.name,
                    price_total=float(item["price"]),
                    currency=currency,
                    adults=query.adults,
                    airline=" + ".join(airlines),
                    flight_number=" / ".join(leg.get("flight_number", "") for leg in legs),
                    departure_at=datetime.strptime(
                        first["departure_airport"]["time"], "%Y-%m-%d %H:%M"
                    ),
                    arrival_at=datetime.strptime(last["arrival_airport"]["time"], "%Y-%m-%d %H:%M"),
                    duration_minutes=int(
                        item.get("total_duration") or sum(leg.get("duration", 0) for leg in legs)
                    ),
                    stops=stops,
                    connections=[lay["id"] for lay in item.get("layovers", []) if "id" in lay],
                    cabin=query.cabin,
                    baggage_included=bags,
                    fare_conditions=None,
                    deeplink=link,
                    departure_date=query.departure_date,
                    return_date=query.return_date,
                )
            )
        return offers
