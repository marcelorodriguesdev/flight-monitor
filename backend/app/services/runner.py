"""Ponto único para executar a coleta de uma rota (agendador e "buscar agora")."""

from __future__ import annotations

import asyncio
from collections import defaultdict

from app.db import SessionLocal
from app.logging_setup import get_logger
from app.models import Route, Search
from app.services.alerts import evaluate_and_notify
from app.services.collector import collect_route

log = get_logger(__name__)
_locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)


async def run_route(route_id: int, trigger: str = "schedule") -> Search | None:
    """Coleta + alertas. Evita duas coletas simultâneas da mesma rota."""
    async with _locks[route_id]:
        with SessionLocal() as db:
            route = db.get(Route, route_id)
            if route is None:
                log.warning("run_route_missing", route_id=route_id)
                return None
            try:
                search = await collect_route(db, route, trigger=trigger)
            except Exception:
                log.exception("collect_failed", route_id=route_id)
                db.rollback()
                return None
            try:
                await evaluate_and_notify(db, route, search)
            except Exception:
                log.exception("alerts_failed", route_id=route_id)
                db.rollback()
            return search
