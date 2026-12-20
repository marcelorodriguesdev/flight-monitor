"""Provider de demonstração: gera ofertas sintéticas e determinísticas.

Permite usar o painel sem nenhuma chave de API. As ofertas são claramente rotuladas
com o prefixo ``demo:`` e os links levam a uma busca real no Google Flights.
"""

from __future__ import annotations

import hashlib
import math
import random
from datetime import UTC, datetime, time, timedelta
from urllib.parse import quote_plus

from app.providers.base import FlightProvider, Offer, SearchQuery, register_provider

DOMESTIC = {
    "GRU",
    "CGH",
    "GIG",
    "SDU",
    "BSB",
    "CNF",
    "SSA",
    "REC",
    "FOR",
    "POA",
    "CWB",
    "FLN",
    "VCP",
    "BEL",
    "MAO",
    "NAT",
    "MCZ",
    "VIX",
    "GYN",
    "CGB",
    "IGU",
    "JPA",
    "AJU",
    "SLZ",
}
BR_AIRLINES = [("LATAM", "LA"), ("GOL", "G3"), ("Azul", "AD")]
INTL_AIRLINES = [
    ("LATAM", "LA"),
    ("TAP Air Portugal", "TP"),
    ("American Airlines", "AA"),
    ("Air France", "AF"),
    ("Iberia", "IB"),
    ("Copa Airlines", "CM"),
]
HUBS_BR = ["GRU", "BSB", "CNF", "VCP", "GIG"]
HUBS_INTL = ["LIS", "MAD", "PTY", "MIA", "CDG", "GRU"]
DEMO_SOURCES = ["demo:google_flights", "demo:kiwi", "demo:amadeus"]
CABIN_MULT = {"ECONOMY": 1.0, "PREMIUM_ECONOMY": 1.7, "BUSINESS": 3.5, "FIRST": 6.0}


def _seed(*parts: object) -> int:
    raw = "|".join(str(p) for p in parts).encode()
    return int(hashlib.sha256(raw).hexdigest()[:12], 16)


def google_flights_link(q: SearchQuery) -> str:
    text = f"Flights from {q.origin} to {q.destination} on {q.departure_date.isoformat()}"
    if q.return_date:
        text += f" returning {q.return_date.isoformat()}"
    return f"https://www.google.com/travel/flights?q={quote_plus(text)}"


@register_provider
class DemoProvider(FlightProvider):
    name = "demo"
    label = "Demonstração (dados sintéticos)"
    kind = "demo"

    def __init__(self, now: datetime | None = None) -> None:
        self._now = now

    def is_configured(self) -> bool:
        return True

    async def search(self, query: SearchQuery) -> list[Offer]:
        return self.generate(query, self._now or datetime.now(UTC).replace(tzinfo=None))

    def generate(self, q: SearchQuery, now: datetime) -> list[Offer]:
        domestic = q.origin in DOMESTIC and q.destination in DOMESTIC
        route_seed = _seed(q.origin, q.destination)
        base: float = (450 + route_seed % 900) if domestic else (2800 + route_seed % 3500)
        base *= CABIN_MULT.get(q.cabin, 1.0)
        if q.return_date:
            base *= 1.8

        # Antecedência: mais caro perto da data; ondulação semanal e ruído por coleta.
        days_ahead = max((q.departure_date - now.date()).days, 0)
        urgency = 1.0 + max(0, 21 - days_ahead) * 0.03
        weekday = 1.12 if q.departure_date.weekday() in (4, 6) else 1.0
        wave = 1.0 + 0.12 * math.sin((now.toordinal() + route_seed % 17) / 4.5)
        slot = now.hour // 6
        rng = random.Random(_seed(route_seed, q.departure_date, q.return_date, now.date(), slot))
        airlines = BR_AIRLINES if domestic else INTL_AIRLINES
        hubs = HUBS_BR if domestic else HUBS_INTL

        offers: list[Offer] = []
        for source in DEMO_SOURCES:
            src_bias = 1.0 + (DEMO_SOURCES.index(source) - 1) * 0.04
            for _ in range(rng.randint(3, 6)):
                airline, code = rng.choice(airlines)
                stops = rng.choice([0, 0, 1, 1, 2]) if not domestic else rng.choice([0, 0, 0, 1])
                if q.max_stops is not None:
                    stops = min(stops, q.max_stops)
                connections = rng.sample(
                    [h for h in hubs if h not in (q.origin, q.destination)], k=stops
                )
                base_dur = (80 + route_seed % 150) if domestic else (540 + route_seed % 420)
                duration = int(base_dur + stops * rng.randint(70, 240))
                dep_time = time(rng.choice(range(5, 23)), rng.choice([0, 15, 30, 45]))
                departure = datetime.combine(q.departure_date, dep_time)
                arrival = departure + timedelta(minutes=duration)
                noise = rng.uniform(0.88, 1.18)
                stop_disc = 1.0 - 0.07 * stops
                price_pp = base * urgency * weekday * wave * src_bias * noise * stop_disc
                baggage = rng.random() < (0.35 if domestic else 0.8)
                if baggage:
                    price_pp *= 1.06
                offers.append(
                    Offer(
                        source=source,
                        price_total=round(price_pp * q.adults, 2),
                        currency="BRL",
                        adults=q.adults,
                        airline=airline,
                        flight_number=f"{code}{rng.randint(1000, 9999)}",
                        departure_at=departure,
                        arrival_at=arrival,
                        duration_minutes=duration,
                        stops=stops,
                        connections=connections,
                        cabin=q.cabin,
                        baggage_included=baggage,
                        fare_conditions=rng.choice(
                            [
                                "Remarcação com taxa; sem reembolso",
                                "Remarcação gratuita; reembolso com multa",
                                "Tarifa flexível: remarcação e reembolso sem taxa",
                                None,
                            ]
                        ),
                        deeplink=google_flights_link(q),
                        departure_date=q.departure_date,
                        return_date=q.return_date,
                    )
                )
        return offers
