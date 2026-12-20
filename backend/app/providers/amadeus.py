"""Amadeus Self-Service — Flight Offers Search v2.

Docs: https://developers.amadeus.com/self-service/category/flights/api-doc/flight-offers-search
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

import httpx

from app.config import get_settings
from app.providers.base import (
    FlightProvider,
    Offer,
    ProviderNotConfigured,
    ProviderUnavailable,
    SearchQuery,
    parse_iso_duration,
    register_provider,
)


@register_provider
class AmadeusProvider(FlightProvider):
    name = "amadeus"
    label = "Amadeus Self-Service"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        s = get_settings()
        self._id = s.amadeus_client_id.get_secret_value() if s.amadeus_client_id else None
        self._secret = (
            s.amadeus_client_secret.get_secret_value() if s.amadeus_client_secret else None
        )
        self._base_url = s.amadeus_base_url
        self._client_obj = client
        self._token: str | None = None
        self._token_exp = 0.0

    @property
    def _client(self) -> httpx.AsyncClient:
        if self._client_obj is None:
            self._client_obj = httpx.AsyncClient(base_url=self._base_url, timeout=20)
        return self._client_obj

    def is_configured(self) -> bool:
        return bool(self._id and self._secret)

    async def _get_token(self) -> str:
        if self._token and time.monotonic() < self._token_exp - 60:
            return self._token
        if not self.is_configured():
            raise ProviderNotConfigured("AMADEUS_CLIENT_ID/SECRET ausentes")
        resp = await self._client.post(
            "/v1/security/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": self._id,
                "client_secret": self._secret,
            },
        )
        resp.raise_for_status()
        payload = resp.json()
        self._token = str(payload["access_token"])
        self._token_exp = time.monotonic() + float(payload.get("expires_in", 1799))
        return self._token

    async def search(self, query: SearchQuery) -> list[Offer]:
        token = await self._get_token()
        params: dict[str, Any] = {
            "originLocationCode": query.origin,
            "destinationLocationCode": query.destination,
            "departureDate": query.departure_date.isoformat(),
            "adults": query.adults,
            "travelClass": query.cabin,
            "currencyCode": query.currency,
            "max": 50,
        }
        if query.return_date:
            params["returnDate"] = query.return_date.isoformat()
        if query.max_stops == 0:
            params["nonStop"] = "true"
        resp = await self._client.get(
            "/v2/shopping/flight-offers",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
        )
        if resp.status_code in (401, 403):
            raise ProviderUnavailable(f"Amadeus recusou acesso ({resp.status_code})")
        resp.raise_for_status()
        return self.parse(resp.json(), query)

    def parse(self, payload: dict[str, Any], query: SearchQuery) -> list[Offer]:
        carriers: dict[str, str] = payload.get("dictionaries", {}).get("carriers", {})
        offers: list[Offer] = []
        for item in payload.get("data", []):
            outbound = item["itineraries"][0]
            segments = outbound["segments"]
            stops = len(segments) - 1
            if query.max_stops is not None and stops > query.max_stops:
                continue
            carrier = (item.get("validatingAirlineCodes") or [segments[0]["carrierCode"]])[0]
            bags = None
            conditions = None
            try:
                tp = item["travelerPricings"][0]
                fare = tp["fareDetailsBySegment"][0]
                included = fare.get("includedCheckedBags")
                if included is not None:
                    bags = bool(included.get("quantity") or included.get("weight"))
                conditions = fare.get("brandedFare") or fare.get("fareBasis")
            except (KeyError, IndexError):
                pass
            offers.append(
                Offer(
                    source=self.name,
                    price_total=float(item["price"]["grandTotal"]),
                    currency=item["price"]["currency"],
                    adults=query.adults,
                    airline=carriers.get(carrier, carrier).title(),
                    flight_number=" / ".join(f"{s['carrierCode']}{s['number']}" for s in segments),
                    departure_at=datetime.fromisoformat(segments[0]["departure"]["at"]),
                    arrival_at=datetime.fromisoformat(segments[-1]["arrival"]["at"]),
                    duration_minutes=parse_iso_duration(outbound.get("duration", "")),
                    stops=stops,
                    connections=[s["arrival"]["iataCode"] for s in segments[:-1]],
                    cabin=query.cabin,
                    baggage_included=bags,
                    fare_conditions=(f"Tarifa {conditions}" if conditions else None),
                    deeplink=None,  # sem link de compra: o coletor usa busca no Google Flights
                    departure_date=query.departure_date,
                    return_date=query.return_date,
                )
            )
        return offers

    async def aclose(self) -> None:
        if self._client_obj is not None:
            await self._client_obj.aclose()
