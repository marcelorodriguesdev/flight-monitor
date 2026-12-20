"""Endpoints auxiliares: health, aeroportos, status das fontes, alertas."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.jobs.scheduler import scheduler
from app.models import Alert, Search
from app.providers.base import registry
from app.schemas import Airport, AlertOut, ProviderInfo
from app.services.airports import search_airports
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
async def test_notification(channel: str) -> dict[str, str]:
    n = notifiers().get(channel)
    if n is None:
        raise HTTPException(404, "Canal desconhecido")
    if not n.is_configured():
        raise HTTPException(400, f"Canal '{channel}' não configurado no .env")
    try:
        await n.send("✈️ Teste do Monitor de Passagens", "Se você recebeu isto, o canal funciona.")
    except Exception as exc:
        raise HTTPException(502, f"Falha ao enviar: {type(exc).__name__}: {exc}") from exc
    return {"status": "enviado"}
