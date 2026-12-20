"""Comparador de preços, expansão de datas e agendador."""

from datetime import date, datetime, timedelta

from app.models import Route
from app.services.comparator import compare, percentile_rank
from app.services.dates import build_queries, departure_dates

NOW = datetime(2026, 12, 20, 12)


def _series(prices: list[float], step_days: float = 1.0) -> list[tuple[datetime, float]]:
    n = len(prices)
    return [(NOW - timedelta(days=(n - 1 - i) * step_days), p) for i, p in enumerate(prices)]


def test_empty_series() -> None:
    c = compare([], NOW)
    assert c.current is None and not c.good_moment
    assert "Ainda não há coletas" in c.explanation


def test_vs_previous_and_windows() -> None:
    # 100 dias de histórico: os primeiros 70 a 1000, os últimos 30 a 800, atual 700
    prices = [1000.0] * 70 + [800.0] * 29 + [700.0]
    c = compare(_series(prices), NOW)
    assert c.current == 700 and c.previous == 800
    assert c.change_abs == -100 and c.change_pct == -12.5
    assert c.window_30.min == 700 and c.window_30.samples == 31
    assert c.window_90.samples == 91
    assert c.all_time_min == 700 and c.diff_vs_all_time_min_pct == 0
    assert c.percentile == 0.0
    assert c.good_moment
    assert "bom momento" in c.explanation


def test_not_good_when_expensive() -> None:
    c = compare(_series([500, 520, 510, 530, 505, 600]), NOW)
    assert c.percentile == 100.0 and not c.good_moment


def test_needs_min_samples() -> None:
    c = compare(_series([900, 800, 100]), NOW, min_samples=5)
    assert not c.good_moment and "insuficiente" in c.explanation


def test_percentile_rank() -> None:
    assert percentile_rank([], 1) is None
    assert percentile_rank([1, 2, 3, 4], 2) == 50.0
    assert percentile_rank([10, 20, 30, 40, 50], 5) == 0.0


def _route(**kw: object) -> Route:
    base: dict[str, object] = dict(
        origin="GRU",
        destination="REC",
        trip_type="round_trip",
        date_mode="fixed",
        flex_days=3,
        adults=1,
        cabin="ECONOMY",
    )
    base.update(kw)
    return Route(**base)


def test_dates_fixed_flex_month() -> None:
    today = date(2027, 1, 1)
    r = _route(departure_date=date(2027, 2, 10), return_date=date(2027, 2, 17))
    [q] = build_queries(r, 10, today)
    assert q.return_date == date(2027, 2, 17)

    r = _route(date_mode="flex", departure_date=date(2027, 2, 10), return_date=date(2027, 2, 17))
    qs = build_queries(r, 10, today)
    assert [q.departure_date.day for q in qs] == [7, 8, 9, 10, 11, 12, 13]
    assert all((q.return_date - q.departure_date).days == 7 for q in qs)  # type: ignore[operator]

    r = _route(date_mode="month", month="2027-02", trip_length_days=5)
    ds = departure_dates(r, 10, today)
    assert len(ds) == 10 and ds[0] == date(2027, 2, 1) and ds[-1] == date(2027, 2, 28)

    # Datas passadas são descartadas
    r = _route(date_mode="flex", departure_date=date(2027, 1, 2), trip_type="one_way")
    assert departure_dates(r, 10, today)[0] == date(2027, 1, 1)
    assert build_queries(r, 10, today)[0].return_date is None


def test_scheduler_trigger_hours() -> None:
    from app.jobs.scheduler import HOURS, trigger_for

    assert HOURS == {1: "8", 2: "8,20", 4: "2,8,14,20"}
    t = trigger_for(4)
    assert "hour='2,8,14,20'" in str(t)
