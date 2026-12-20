"""Dados de exemplo: 3 rotas com ~60 dias de histórico gerado pelo provider demo.

Roda automaticamente na primeira subida quando SEED_DEMO=true e não há rotas,
ou manualmente com ``python -m app.services.seed``.
"""

from __future__ import annotations

import asyncio
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SessionLocal, utcnow
from app.logging_setup import get_logger
from app.models import Route
from app.providers.demo import DemoProvider
from app.services.alerts import evaluate_and_notify
from app.services.collector import collect_route
from app.services.fx import FxService

log = get_logger(__name__)


def _next_month(today: date, offset: int = 2) -> str:
    y, m = today.year, today.month + offset
    while m > 12:
        y, m = y + 1, m - 12
    return f"{y:04d}-{m:02d}"


def demo_routes(today: date) -> list[Route]:
    dep = today + timedelta(days=45)
    return [
        Route(
            name="Férias no Nordeste",
            origin="GRU",
            destination="REC",
            trip_type="round_trip",
            date_mode="flex",
            departure_date=dep,
            return_date=dep + timedelta(days=7),
            flex_days=3,
            adults=2,
            cabin="ECONOMY",
            max_stops=1,
            target_price=2900,
            alert_drop_percent=10,
            alert_channels=[],
            frequency_per_day=2,
        ),
        Route(
            name="Lisboa no próximo trimestre",
            origin="GRU",
            destination="LIS",
            trip_type="round_trip",
            date_mode="month",
            month=_next_month(today, 3),
            trip_length_days=12,
            adults=1,
            cabin="ECONOMY",
            max_stops=1,
            target_price=4500,
            alert_channels=[],
            frequency_per_day=1,
        ),
        Route(
            name="Reunião em Brasília",
            origin="CGH",
            destination="BSB",
            trip_type="one_way",
            date_mode="fixed",
            departure_date=today + timedelta(days=20),
            adults=1,
            cabin="ECONOMY",
            max_stops=0,
            target_price=900,
            alert_channels=[],
            frequency_per_day=4,
        ),
    ]


async def seed(db: Session, days: int = 60, per_day: int = 2) -> int:
    if db.scalar(select(func.count(Route.id))):
        return 0
    now = utcnow()
    fx = FxService()
    routes = demo_routes(now.date())
    db.add_all(routes)
    db.commit()
    for route in routes:
        for d in range(days, -1, -1):
            for slot in range(per_day):
                t = (now - timedelta(days=d)).replace(
                    hour=8 + slot * 12, minute=0, second=0, microsecond=0
                )
                if t > now:
                    continue
                search = await collect_route(
                    db, route, trigger="seed", providers=[DemoProvider(now=t)], now=t, fx=fx
                )
                for alert in await evaluate_and_notify(db, route, search, channel_impl={}):
                    alert.created_at = t
                db.commit()
    log.info("seed_done", routes=len(routes))
    return len(routes)


async def _main() -> None:
    with SessionLocal() as db:
        n = await seed(db)
        print(f"{n} rotas de exemplo criadas" if n else "Banco já tem rotas; seed ignorado")


if __name__ == "__main__":
    asyncio.run(_main())
