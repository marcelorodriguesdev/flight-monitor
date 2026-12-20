"""Kiwi.com Tequila — /v2/search.

Docs: https://tequila.kiwi.com/portal/docs/tequila_api/search_api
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

CABIN = {"ECONOMY": "M", "PREMIUM_ECONOMY": "W", "BUSINESS": "C", "FIRST": "F"}


def _br(d: Any) -> str:
    return str(d.strftime("%d/%m/%Y"))


@register_provider
class KiwiProvider(HttpProvider):
    name = "kiwi"
    label = "Kiwi.com (Tequila)"

    def _key(self) -> str | None:
        k = get_settings().kiwi_api_key
        return k.get_secret_value() if k else None

    def is_configured(self) -> bool:
        return bool(self._key())

    async def search(self, query: SearchQuery) -> list[Offer]:
        params: dict[str, Any] = {
            "fly_from": query.origin,
            "fly_to": query.destination,
            "date_from": _br(query.departure_date),
            "date_to": _br(query.departure_date),
            "adults": query.adults,
            "selected_cabins": CABIN.get(query.cabin, "M"),
            "curr": query.currency,
            "locale": "pt",
            "limit": 50,
        }
        if query.return_date:
            params["return_from"] = params["return_to"] = _br(query.return_date)
        if query.max_stops is not None:
            params["max_stopovers"] = query.max_stops
        resp = await self.client.get(
            f"{get_settings().kiwi_base_url}/v2/search",
            params=params,
            headers={"apikey": self._key() or ""},
        )
        raise_for_access(resp.status_code, "Kiwi")
        resp.raise_for_status()
        return self.parse(resp.json(), query)

    def parse(self, payload: dict[str, Any], query: SearchQuery) -> list[Offer]:
        currency = payload.get("currency", query.currency)
        offers: list[Offer] = []
        for item in payload.get("data", []):
            outbound = [seg for seg in item.get("route", []) if not seg.get("return")]
            if not outbound:
                continue
            stops = len(outbound) - 1
            if query.max_stops is not None and stops > query.max_stops:
                continue
            dep = datetime.fromisoformat(outbound[0]["local_departure"].replace("Z", ""))
            arr = datetime.fromisoformat(outbound[-1]["local_arrival"].replace("Z", ""))
            secs = (item.get("duration") or {}).get("departure")
            bags_price = item.get("bags_price") or {}
            offers.append(
                Offer(
                    source=self.name,
                    price_total=float(item["price"]),
                    currency=currency,
                    adults=query.adults,
                    airline=" + ".join(dict.fromkeys(s["airline"] for s in outbound)),
                    flight_number=" / ".join(f"{s['airline']}{s['flight_no']}" for s in outbound),
                    departure_at=dep,
                    arrival_at=arr,
                    duration_minutes=int(secs // 60) if secs else int((arr - dep).seconds / 60),
                    stops=stops,
                    connections=[s["flyTo"] for s in outbound[:-1]],
                    cabin=query.cabin,
                    # Kiwi informa preço de mala despachada à parte: preço 0 => inclusa.
                    baggage_included=(float(bags_price["1"]) == 0) if "1" in bags_price else None,
                    fare_conditions=(
                        "Kiwi Guarantee; regras de remarcação no site"
                        if item.get("deep_link")
                        else None
                    ),
                    deeplink=item.get("deep_link"),
                    departure_date=query.departure_date,
                    return_date=query.return_date,
                )
            )
        return offers
