"""Endpoints auxiliares: health, aeroportos, status das fontes, alertas."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.jobs.scheduler import scheduler
from app.models import Alert, Offer, Route, Search
from app.providers.base import registry
from app.schemas import Airport, AlertOut, ProviderInfo
from app.services.airports import search_airports
from app.services.alerts import best_offer
from app.services.email_template import render_alert
from app.services.notifier import notifiers

router = APIRouter(tags=["meta"])
DB = Annotated[Session, Depends(get_db)]


@router.get("/health")
def health(db: DB) -> dict[str, Any]:
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "erro",
        "scheduler": "rodando" if scheduler.running else "parado",
        "jobs": len(scheduler.get_jobs()) if scheduler.running else 0,
    }


@router.get("/api/airports", response_model=list[Airport])
def airports(q: str = Query(..., min_length=1), limit: int = Query(10, le=30)) -> list[Airport]:
    return search_airports(q, limit)


@router.get("/api/providers", response_model=list[ProviderInfo])
def providers(db: DB) -> list[ProviderInfo]:
    """Fontes conhecidas, se estão habilitadas/configuradas e o último status observado."""
    enabled = set(get_settings().provider_names)
    recent = db.scalars(
        select(Search)
        .where(Search.status != "running")
        .order_by(Search.started_at.desc())
        .limit(50)
    ).all()
    out: list[ProviderInfo] = []
    for name, cls in sorted(registry().items()):
        info = ProviderInfo(
            name=name,
            label=cls.label,
            kind=cls.kind,
            enabled=name in enabled,
            configured=cls().is_configured(),
        )
        for s in recent:
            st = (s.provider_status or {}).get(name)
            if st:
                info.last_status = st.get("status")
                info.last_elapsed_ms = st.get("elapsed_ms")
                info.last_error = st.get("error")
                info.last_checked_at = s.finished_at or s.started_at
                break
        out.append(info)
    return out


@router.get("/api/alerts", response_model=list[AlertOut])
def recent_alerts(db: DB, limit: int = Query(30, le=200)) -> list[Alert]:
    return list(db.scalars(select(Alert).order_by(Alert.created_at.desc()).limit(limit)))


@router.get("/api/notifications/channels")
def channels() -> dict[str, bool]:
    return {name: n.is_configured() for name, n in notifiers().items()}


@router.post("/api/notifications/test")
async def test_notification(channel: str, db: DB, route_id: int | None = None) -> dict[str, str]:
    """Envia um teste. Com ``route_id``, usa a melhor oferta da última coleta da rota."""
    n = notifiers().get(channel)
    if n is None:
        raise HTTPException(404, "Canal desconhecido")
    if not n.is_configured():
        raise HTTPException(400, f"Canal '{channel}' não configurado no .env")
    subject, body, html = (
        "✈️ Teste do Monitor de Passagens",
        "Se você recebeu isto, o canal funciona.",
        None,
    )
    if route_id is not None:
        route = db.get(Route, route_id)
        if route is None:
            raise HTTPException(404, "Rota não encontrada")
        search_id = db.scalar(
            select(Offer.search_id)
            .where(Offer.route_id == route_id)
            .order_by(Offer.search_id.desc())
            .limit(1)
        )
        offer = best_offer(db, search_id) if search_id is not None else None
        if offer is None:
            raise HTTPException(409, "A rota ainda não tem ofertas coletadas")
        content = render_alert(
            route, offer, "Exemplo de alerta desta rota.", get_settings().public_app_url
        )
        subject, body, html = f"[Teste] {content.subject}", content.text, content.html
    try:
        await n.send(subject, body, html)
    except Exception as exc:
        raise HTTPException(502, f"Falha ao enviar: {type(exc).__name__}: {exc}") from exc
    return {"status": "enviado"}
