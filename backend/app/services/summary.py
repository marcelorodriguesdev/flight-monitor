"""Resumo de rota para os cards do dashboard."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.config import get_settings
from app.schemas import RouteSummary, SparkPoint
from app.services.comparator import best_price_series, compare


def route_summary(db: Session, route_id: int, now: datetime) -> RouteSummary:
    s = get_settings()
    series = best_price_series(db, route_id)
    if not series:
        return RouteSummary()
    cmp = compare(series, now, s.good_moment_percentile, s.good_moment_min_samples)
    return RouteSummary(
        best_price=cmp.current,
        previous_price=cmp.previous,
        change_abs=cmp.change_abs,
        change_pct=cmp.change_pct,
        last_collected_at=series[-1][0],
        sparkline=[SparkPoint(t=t, price=p) for t, p in series[-30:]],
        good_moment=cmp.good_moment,
    )
