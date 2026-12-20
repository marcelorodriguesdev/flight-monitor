"""Coleta de preços de uma rota: consulta providers, normaliza em BRL e persiste."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import utcnow
from app.logging_setup import get_logger
from app.models import Offer as OfferRow
from app.models import PriceSnapshot, Route, Search
from app.providers.base import FlightProvider, Offer, SearchQuery
from app.providers.demo import google_flights_link
from app.services.dates import build_queries
from app.services.fx import FxService, fx_service
from app.services.orchestrator import run_search

log = get_logger(__name__)


async def collect_route(
    db: Session,
    route: Route,
    trigger: str = "schedule",
    providers: list[FlightProvider] | None = None,
    now: datetime | None = None,
    fx: FxService | None = None,
) -> Search:
    settings = get_settings()
    fx = fx or fx_service
    collected_at = now or utcnow()
    search = Search(route_id=route.id, trigger=trigger, status="running", started_at=collected_at)
    db.add(search)
    db.flush()

    queries = build_queries(route, settings.max_dates_per_search, today=collected_at.date())
    if not queries:
        search.status = "failed"
        search.provider_status = {"_": {"status": "error", "error": "Nenhuma data futura"}}
        search.finished_at = utcnow() if now is None else now
        db.commit()
        return search

    results = await run_search(queries, providers)
    query_by_key = {(q.origin, q.departure_date): q for q in queries}

    rows: list[OfferRow] = []
    best_by_key: dict[tuple[str, date], float] = defaultdict(lambda: float("inf"))
    for res in results:
        for offer in res.offers:
            row = await _to_row(offer, route, search, collected_at, fx, query_by_key)
            if row is None:
                continue
            rows.append(row)
            key = (row.source, row.departure_date)
            best_by_key[key] = min(best_by_key[key], row.price_total_brl)

    db.add_all(rows)
    db.add_all(
        PriceSnapshot(
            route_id=route.id,
            search_id=search.id,
            source=src,
            departure_date=dep,
            min_price_brl=round(price, 2),
            collected_at=collected_at,
        )
        for (src, dep), price in best_by_key.items()
    )

    statuses = {r.name: r.as_dict() for r in results}
    active = [r for r in results if r.status != "not_configured"]
    ok = [r for r in active if r.status in ("ok", "slow")]
    search.provider_status = statuses
    search.offers_count = len(rows)
    search.best_price = min((r.price_total_brl for r in rows), default=None)
    search.status = "ok" if ok and len(ok) == len(active) else ("partial" if rows else "failed")
    search.finished_at = now or utcnow()
    route.last_run_at = collected_at
    db.commit()
    log.info(
        "collect_done",
        route_id=route.id,
        search_id=search.id,
        offers=len(rows),
        best=search.best_price,
        status=search.status,
    )
    return search


async def _to_row(
    offer: Offer,
    route: Route,
    search: Search,
    collected_at: datetime,
    fx: FxService,
    queries: dict[tuple[str, date], SearchQuery],
) -> OfferRow | None:
    try:
        rate, _ = await fx.rate_to_brl(offer.currency)
    except ValueError:
        log.warning("offer_skipped_no_fx", currency=offer.currency, source=offer.source)
        return None
    total = round(offer.price_total * rate, 2)
    q = queries.get((offer.origin or route.origin, offer.departure_date))
    return OfferRow(
        search_id=search.id,
        route_id=route.id,
        source=offer.source,
        origin=offer.origin or route.origin,
        price_total_brl=total,
        price_per_pax_brl=round(total / max(offer.adults, 1), 2),
        original_price=offer.price_total,
        original_currency=offer.currency.upper(),
        fx_rate=rate,
        airline=offer.airline,
        flight_number=offer.flight_number,
        departure_at=offer.departure_at.replace(tzinfo=None),
        arrival_at=offer.arrival_at.replace(tzinfo=None),
        duration_minutes=offer.duration_minutes,
        stops=offer.stops,
        connections=offer.connections,
        cabin=offer.cabin,
        baggage_included=offer.baggage_included,
        fare_conditions=offer.fare_conditions,
        deeplink=offer.deeplink or (google_flights_link(q) if q else None),
        departure_date=offer.departure_date,
        return_date=offer.return_date,
        collected_at=collected_at,
    )
