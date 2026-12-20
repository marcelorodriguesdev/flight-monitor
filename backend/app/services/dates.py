"""Expande uma rota (datas fixas, ±N dias ou mês inteiro) em consultas concretas."""

from __future__ import annotations

from datetime import date, timedelta

from app.models import Route
from app.providers.base import SearchQuery


def _month_days(month: str) -> list[date]:
    year, mon = (int(x) for x in month.split("-"))
    d = date(year, mon, 1)
    days: list[date] = []
    while d.month == mon:
        days.append(d)
        d += timedelta(days=1)
    return days


def _spread(items: list[date], limit: int) -> list[date]:
    """Amostra uniformemente até `limit` itens (mantendo primeiro e último)."""
    if len(items) <= limit or limit <= 0:
        return items
    if limit == 1:
        return [items[len(items) // 2]]
    step = (len(items) - 1) / (limit - 1)
    return sorted({items[round(i * step)] for i in range(limit)})


def departure_dates(route: Route, max_dates: int, today: date | None = None) -> list[date]:
    today = today or date.today()
    if route.date_mode == "month" and route.month:
        candidates = _month_days(route.month)
    elif route.date_mode == "flex" and route.departure_date:
        n = route.flex_days
        candidates = [route.departure_date + timedelta(days=i) for i in range(-n, n + 1)]
    elif route.departure_date:
        candidates = [route.departure_date]
    else:
        candidates = []
    future = [d for d in candidates if d >= today]
    return _spread(future, max_dates)


def stay_length(route: Route) -> int | None:
    if route.trip_type != "round_trip":
        return None
    if route.trip_length_days:
        return route.trip_length_days
    if route.departure_date and route.return_date:
        return max((route.return_date - route.departure_date).days, 0)
    return 7


def build_queries(route: Route, max_dates: int, today: date | None = None) -> list[SearchQuery]:
    stay = stay_length(route)
    queries = []
    origins = [route.origin, *(route.extra_origins or [])]
    for origin in dict.fromkeys(origins):
        for dep in departure_dates(route, max_dates, today):
            queries.append(
                SearchQuery(
                    origin=origin,
                    destination=route.destination,
                    departure_date=dep,
                    return_date=(dep + timedelta(days=stay)) if stay is not None else None,
                    adults=route.adults,
                    cabin=route.cabin,
                    max_stops=route.max_stops,
                )
            )
    return queries
