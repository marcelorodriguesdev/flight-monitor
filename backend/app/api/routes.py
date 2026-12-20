"""Endpoints REST de rotas monitoradas, ofertas, histórico e exportação."""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db, utcnow
from app.jobs import scheduler as sched
from app.models import Alert, Offer, PriceSnapshot, Route, Search
from app.schemas import (
    AlertOut,
    CalendarDay,
    Comparison,
    HistoryPoint,
    OfferOut,
    RouteIn,
    RouteOut,
    SearchOut,
)
from app.services.comparator import compare_route, latest_search
from app.services.export import offers_csv
from app.services.runner import run_route
from app.services.summary import route_summary

router = APIRouter(prefix="/api/routes", tags=["rotas"])
DB = Annotated[Session, Depends(get_db)]


def _get_route(db: Session, route_id: int) -> Route:
    route = db.get(Route, route_id)
    if route is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rota não encontrada")
    return route


def _out(db: Session, route: Route) -> RouteOut:
    out = RouteOut.model_validate(route)
    out.summary = route_summary(db, route.id, utcnow())
    return out


def _sync_schedule(route: Route) -> None:
    if get_settings().enable_scheduler:
        sched.schedule_route(route)


@router.get("", response_model=list[RouteOut])
def list_routes(db: DB) -> list[RouteOut]:
    routes = db.scalars(select(Route).order_by(Route.created_at.desc())).all()
    return [_out(db, r) for r in routes]


@router.post("", response_model=RouteOut, status_code=status.HTTP_201_CREATED)
def create_route(payload: RouteIn, db: DB) -> RouteOut:
    route = Route(**payload.model_dump())
    db.add(route)
    db.commit()
    db.refresh(route)
    _sync_schedule(route)
    return _out(db, route)


@router.get("/{route_id}", response_model=RouteOut)
def get_route(route_id: int, db: DB) -> RouteOut:
    return _out(db, _get_route(db, route_id))


@router.put("/{route_id}", response_model=RouteOut)
def update_route(route_id: int, payload: RouteIn, db: DB) -> RouteOut:
    route = _get_route(db, route_id)
    for key, value in payload.model_dump().items():
        setattr(route, key, value)
    db.commit()
    db.refresh(route)
    _sync_schedule(route)
    return _out(db, route)


@router.delete("/{route_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_route(route_id: int, db: DB) -> Response:
    route = _get_route(db, route_id)
    # Apaga dependentes explicitamente (SQLite não aplica ON DELETE sem PRAGMA).
    for model in (Alert, PriceSnapshot, Offer):
        db.query(model).filter(model.route_id == route_id).delete()
    db.query(Search).filter(Search.route_id == route_id).delete()
    db.delete(route)
    db.commit()
    if get_settings().enable_scheduler:
        sched.unschedule_route(route_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{route_id}/search", response_model=SearchOut)
async def search_now(route_id: int, db: DB) -> Search:
    """Botão "buscar agora": executa a coleta imediatamente e devolve o resultado."""
    _get_route(db, route_id)
    search = await run_route(route_id, trigger="manual")
    if search is None:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Falha ao executar a coleta")
    return search


@router.get("/{route_id}/searches", response_model=list[SearchOut])
def list_searches(route_id: int, db: DB, limit: int = Query(20, le=200)) -> list[Search]:
    _get_route(db, route_id)
    return list(
        db.scalars(
            select(Search)
            .where(Search.route_id == route_id)
            .order_by(Search.started_at.desc())
            .limit(limit)
        )
    )


@router.get("/{route_id}/offers", response_model=list[OfferOut])
def list_offers(route_id: int, db: DB, search_id: int | None = None) -> list[Offer]:
    """Ofertas de uma coleta (padrão: a mais recente)."""
    _get_route(db, route_id)
    if search_id is None:
        last = latest_search(db, route_id)
        if last is None:
            return []
        search_id = last.id
    return list(
        db.scalars(
            select(Offer)
            .where(Offer.route_id == route_id, Offer.search_id == search_id)
            .order_by(Offer.price_total_brl)
        )
    )


@router.get("/{route_id}/comparison", response_model=Comparison)
def comparison(route_id: int, db: DB) -> Comparison:
    _get_route(db, route_id)
    return compare_route(db, route_id, utcnow())


@router.get("/{route_id}/history", response_model=list[HistoryPoint])
def history(route_id: int, db: DB, days: int = Query(90, ge=1, le=730)) -> list[HistoryPoint]:
    """Menor preço por coleta e por fonte (base do gráfico de evolução)."""
    _get_route(db, route_id)
    cutoff = utcnow() - timedelta(days=days)
    rows = db.execute(
        select(
            PriceSnapshot.collected_at, PriceSnapshot.source, func.min(PriceSnapshot.min_price_brl)
        )
        .where(PriceSnapshot.route_id == route_id, PriceSnapshot.collected_at >= cutoff)
        .group_by(PriceSnapshot.search_id, PriceSnapshot.collected_at, PriceSnapshot.source)
        .order_by(PriceSnapshot.collected_at)
    ).all()
    return [HistoryPoint(collected_at=t, source=s, price=float(p)) for t, s, p in rows]


@router.get("/{route_id}/calendar", response_model=list[CalendarDay])
def calendar(route_id: int, db: DB) -> list[CalendarDay]:
    """Menor preço por data de partida, usando a coleta mais recente de cada data."""
    _get_route(db, route_id)
    last = latest_search(db, route_id)
    if last is None:
        return []
    rows = db.execute(
        select(
            PriceSnapshot.departure_date, PriceSnapshot.source, PriceSnapshot.min_price_brl
        ).where(PriceSnapshot.search_id == last.id)
    ).all()
    best: dict[object, tuple[float, str]] = {}
    for dep, src, price in rows:
        if dep not in best or price < best[dep][0]:
            best[dep] = (float(price), src)
    return [
        CalendarDay(departure_date=d, price=p, source=s)
        for d, (p, s) in sorted(best.items(), key=lambda x: str(x[0]))
    ]


@router.get("/{route_id}/alerts", response_model=list[AlertOut])
def route_alerts(route_id: int, db: DB) -> list[Alert]:
    _get_route(db, route_id)
    return list(
        db.scalars(
            select(Alert)
            .where(Alert.route_id == route_id)
            .order_by(Alert.created_at.desc())
            .limit(50)
        )
    )


@router.get("/{route_id}/export.csv", response_class=StreamingResponse)
def export_csv(route_id: int, db: DB) -> StreamingResponse:
    route = _get_route(db, route_id)
    filename = f"historico_{route.origin}-{route.destination}_{route.id}.csv"
    return StreamingResponse(
        offers_csv(db, route_id),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
