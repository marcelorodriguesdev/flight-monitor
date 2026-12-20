"""Comparação histórica de preços e indicador "bom momento para comprar".

Funções puras: recebem a série (instante da coleta, menor preço da coleta) em ordem
cronológica e devolvem as métricas. Fáceis de testar e de explicar na tela.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import PriceSnapshot, Search
from app.schemas import Comparison, WindowStats

Point = tuple[datetime, float]


def _pct(a: float | None, b: float | None) -> float | None:
    if a is None or b is None or b == 0:
        return None
    return round((a - b) / b * 100, 2)


def window_stats(
    series: Sequence[Point], now: datetime, days: int, current: float | None
) -> WindowStats:
    cutoff = now - timedelta(days=days)
    prices = [p for t, p in series if t >= cutoff]
    avg = round(sum(prices) / len(prices), 2) if prices else None
    mn = min(prices) if prices else None
    return WindowStats(
        days=days,
        avg=avg,
        min=mn,
        samples=len(prices),
        diff_vs_avg_pct=_pct(current, avg),
        diff_vs_min_pct=_pct(current, mn),
    )


def percentile_rank(history: Sequence[float], value: float) -> float | None:
    """% de coletas anteriores com preço menor ou igual ao valor atual (0 = mais barato já visto)."""
    if not history:
        return None
    below_or_equal = sum(1 for p in history if p <= value)
    return round(below_or_equal / len(history) * 100, 1)


def _brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def compare(
    series: Sequence[Point],
    now: datetime,
    threshold: float = 20.0,
    min_samples: int = 5,
) -> Comparison:
    series = sorted(series, key=lambda x: x[0])
    current = series[-1][1] if series else None
    previous = series[-2][1] if len(series) >= 2 else None
    history = [p for _, p in series[:-1]]
    rank = percentile_rank(history, current) if current is not None else None

    all_min_point = min(series, key=lambda x: x[1]) if series else None
    w30 = window_stats(series, now, 30, current)
    w90 = window_stats(series, now, 90, current)

    enough = len(history) >= min_samples
    good = bool(enough and rank is not None and rank <= threshold)

    if current is None:
        explanation = "Ainda não há coletas para esta rota."
    elif not enough:
        explanation = (
            f"Histórico insuficiente: {len(history)} coleta(s) anterior(es). "
            f"O indicador precisa de pelo menos {min_samples} para ser confiável."
        )
    else:
        assert rank is not None
        explanation = (
            f"Em {rank:.0f}% das {len(history)} coletas anteriores o menor preço foi igual "
            f"ou mais barato que o atual ({_brl(current)}). "
            + (
                f"Como está entre os {threshold:.0f}% mais baratos do histórico, "
                "consideramos um bom momento para comprar."
                if good
                else f"Consideramos 'bom momento' quando fica entre os {threshold:.0f}% "
                "mais baratos do histórico."
            )
            + " Isso não é garantia: preços de passagens variam por demanda e disponibilidade."
        )

    return Comparison(
        current=current,
        previous=previous,
        change_abs=round(current - previous, 2)
        if current is not None and previous is not None
        else None,
        change_pct=_pct(current, previous),
        window_30=w30,
        window_90=w90,
        all_time_min=all_min_point[1] if all_min_point else None,
        all_time_min_at=all_min_point[0] if all_min_point else None,
        diff_vs_all_time_min_pct=_pct(current, all_min_point[1] if all_min_point else None),
        percentile=rank,
        samples=len(series),
        good_moment=good,
        good_moment_threshold=threshold,
        explanation=explanation,
    )


def best_price_series(db: Session, route_id: int) -> list[Point]:
    """Menor preço de cada coleta bem-sucedida (todas as fontes e datas)."""
    rows = db.execute(
        select(PriceSnapshot.collected_at, func.min(PriceSnapshot.min_price_brl))
        .where(PriceSnapshot.route_id == route_id)
        .group_by(PriceSnapshot.search_id, PriceSnapshot.collected_at)
        .order_by(PriceSnapshot.collected_at)
    ).all()
    return [(t, float(p)) for t, p in rows]


def compare_route(db: Session, route_id: int, now: datetime) -> Comparison:
    s = get_settings()
    return compare(
        best_price_series(db, route_id), now, s.good_moment_percentile, s.good_moment_min_samples
    )


def latest_search(db: Session, route_id: int) -> Search | None:
    return db.scalars(
        select(Search)
        .where(Search.route_id == route_id, Search.status != "running")
        .order_by(Search.started_at.desc())
        .limit(1)
    ).first()
