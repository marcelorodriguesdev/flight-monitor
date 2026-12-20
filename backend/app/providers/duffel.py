"""Duffel — Offer Requests (API de reservas; modo de teste com token `duffel_test_...`).

Docs: https://duffel.com/docs/api/v2/offer-requests
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.config import get_settings
from app.providers.base import (
    HttpProvider,
    Offer,
    SearchQuery,
    parse_iso_duration,
    raise_for_access,
    register_provider,
)

CABIN = {
    "ECONOMY": "economy",
    "PREMIUM_ECONOMY": "premium_economy",
    "BUSINESS": "business",
    "FIRST": "first",
}


def _conditions(cond: dict[str, Any] | None) -> str | None:
    if not cond:
        return None
    parts: list[str] = []
    change = cond.get("change_before_departure")
    if change is not None:
        if not change.get("allowed"):
            parts.append("Sem remarcação")
        elif change.get("penalty_amount") and float(change["penalty_amount"]) > 0:
            parts.append(
                f"Remarcação com taxa de {change['penalty_currency']} {change['penalty_amount']}"
            )
        else:
            parts.append("Remarcação gratuita")
    refund = cond.get("refund_before_departure")
    if refund is not None:
        parts.append("Reembolsável" if refund.get("allowed") else "Sem reembolso")
    return "; ".join(parts) or None


@register_provider
class DuffelProvider(HttpProvider):
    name = "duffel"
    label = "Duffel"

    def _token(self) -> str | None:
        t = get_settings().duffel_access_token
        return t.get_secret_value() if t else None

    def is_configured(self) -> bool:
        return bool(self._token())

    async def search(self, query: SearchQuery) -> list[Offer]:
        slices = [
            {
                "origin": query.origin,
                "destination": query.destination,
                "departure_date": query.departure_date.isoformat(),
            }
        ]
        if query.return_date:
            slices.append(
                {
                    "origin": query.destination,
                    "destination": query.origin,
                    "departure_date": query.return_date.isoformat(),
                }
            )
        body: dict[str, Any] = {
            "data": {
                "slices": slices,
                "passengers": [{"type": "adult"} for _ in range(query.adults)],
                "cabin_class": CABIN.get(query.cabin, "economy"),
            }
        }
        if query.max_stops is not None:
            body["data"]["max_connections"] = query.max_stops
        resp = await self.client.post(
            f"{get_settings().duffel_base_url}/air/offer_requests",
            params={"return_offers": "true", "supplier_timeout": 20000},
            json=body,
            headers={"Authorization": f"Bearer {self._token()}", "Duffel-Version": "v2"},
        )
        raise_for_access(resp.status_code, "Duffel")
        resp.raise_for_status()
        return self.parse(resp.json(), query)

    def parse(self, payload: dict[str, Any], query: SearchQuery) -> list[Offer]:
        offers: list[Offer] = []
        for item in (payload.get("data") or {}).get("offers", [])[:60]:
            sl = item["slices"][0]
            segs = sl["segments"]
            stops = len(segs) - 1
            if query.max_stops is not None and stops > query.max_stops:
                continue
            bags: bool | None = None
            try:
                baggages = segs[0]["passengers"][0].get("baggages", [])
                bags = any(b["type"] == "checked" and b.get("quantity", 0) > 0 for b in baggages)
            except (KeyError, IndexError):
                pass
            dep = datetime.fromisoformat(segs[0]["departing_at"])
            arr = datetime.fromisoformat(segs[-1]["arriving_at"])
            offers.append(
                Offer(
                    source=self.name,
                    price_total=float(item["total_amount"]),
                    currency=item["total_currency"],
                    adults=query.adults,
                    airline=item.get("owner", {}).get("name", "?"),
                    flight_number=" / ".join(
                        f"{s['marketing_carrier']['iata_code']}{s['marketing_carrier_flight_number']}"
                        for s in segs
                    ),
                    departure_at=dep,
                    arrival_at=arr,
                    duration_minutes=parse_iso_duration(sl.get("duration") or "")
                    or int((arr - dep).total_seconds() // 60),
                    stops=stops,
                    connections=[s["destination"]["iata_code"] for s in segs[:-1]],
                    cabin=query.cabin,
                    baggage_included=bags,
                    fare_conditions=_conditions(item.get("conditions")),
                    deeplink=None,  # Duffel é API de reserva; sem página pública da oferta
                    departure_date=query.departure_date,
                    return_date=query.return_date,
                )
            )
        return offers
