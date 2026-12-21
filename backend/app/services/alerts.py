"""Regras de alerta (funções puras) e envio pelos canais configurados."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.logging_setup import get_logger
from app.models import Alert, Offer, Route, Search
from app.services.email_template import brl, render_alert
from app.services.notifier import Notifier, notifiers

log = get_logger(__name__)


@dataclass(frozen=True)
class AlertDecision:
    kind: str  # target|drop
    message: str


def check_rules(
    current: float | None,
    previous: float | None,
    target: float | None,
    drop_percent: float | None,
) -> list[AlertDecision]:
    """Decide quais alertas disparar.

    * ``target``: dispara quando o preço CRUZA para baixo do preço-alvo (evita repetir
      a cada coleta enquanto continua abaixo).
    * ``drop``: dispara quando cai pelo menos ``drop_percent``% em relação à coleta anterior.
    """
    if current is None:
        return []
    out: list[AlertDecision] = []
    if target is not None and current <= target and (previous is None or previous > target):
        out.append(
            AlertDecision("target", f"Preço {brl(current)} atingiu o seu alvo de {brl(target)}.")
        )
    if drop_percent and previous and previous > 0:
        drop = (previous - current) / previous * 100
        if drop >= drop_percent:
            out.append(
                AlertDecision(
                    "drop",
                    f"Queda de {drop:.1f}%: de {brl(previous)} para {brl(current)} "
                    f"(limite configurado: {drop_percent:.0f}%).",
                )
            )
    return out


def _previous_best(db: Session, route_id: int, search_id: int) -> float | None:
    return db.scalars(
        select(Search.best_price)
        .where(
            Search.route_id == route_id,
            Search.id != search_id,
            Search.best_price.is_not(None),
            Search.status != "running",
        )
        .order_by(Search.started_at.desc())
        .limit(1)
    ).first()


def best_offer(db: Session, search_id: int) -> Offer | None:
    return db.scalars(
        select(Offer)
        .where(Offer.search_id == search_id)
        .order_by(Offer.price_total_brl, Offer.id)
        .limit(1)
    ).first()


async def evaluate_and_notify(
    db: Session,
    route: Route,
    search: Search,
    channel_impl: dict[str, Notifier] | None = None,
) -> list[Alert]:
    settings = get_settings()
    previous = _previous_best(db, route.id, search.id)
    drop_pct = route.alert_drop_percent or settings.alert_default_drop_percent
    decisions = check_rules(search.best_price, previous, route.target_price, drop_pct)
    if not decisions:
        return []

    impl = channel_impl if channel_impl is not None else notifiers()
    title = f"✈️ {route.name or f'{route.origin} → {route.destination}'}"
    link = f"{settings.public_app_url}/rotas/{route.id}"
    offer = best_offer(db, search.id)
    created: list[Alert] = []
    for d in decisions:
        assert search.best_price is not None
        delivery: dict[str, str] = {}
        subject, body, html = title, f"{d.message}\n\nVer detalhes: {link}", None
        if offer is not None:
            content = render_alert(route, offer, d.message, settings.public_app_url)
            subject, body, html = content.subject, content.text, content.html
        for ch in route.alert_channels or []:
            notifier = impl.get(ch)
            if notifier is None or not notifier.is_configured():
                delivery[ch] = "não configurado"
                continue
            try:
                await notifier.send(subject, body, html)
                delivery[ch] = "enviado"
            except Exception as exc:
                log.warning("alert_send_failed", channel=ch, error=str(exc))
                delivery[ch] = f"falhou: {type(exc).__name__}"
        alert = Alert(
            route_id=route.id,
            search_id=search.id,
            kind=d.kind,
            price_brl=search.best_price,
            previous_price_brl=previous,
            message=d.message,
            channels=list(route.alert_channels or []),
            delivery=delivery,
        )
        db.add(alert)
        created.append(alert)
        log.info("alert_created", route_id=route.id, kind=d.kind, delivery=delivery)
    db.commit()
    return created
