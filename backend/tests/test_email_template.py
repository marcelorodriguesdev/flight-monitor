from datetime import date, datetime
from typing import Any

import pytest

from app.config import Settings
from app.models import Offer, Route
from app.services.email_template import render_alert
from app.services.notifier import EmailNotifier

APP = "http://painel.test"


def make(route: dict[str, Any] | None = None, offer: dict[str, Any] | None = None):
    r = Route(**({"id": 5, "origin": "GRU", "destination": "CNF", "adults": 1} | (route or {})))
    o = Offer(
        **(
            {
                "source": "serpapi",
                "origin": "CGH",
                "price_total_brl": 1256.89,
                "price_per_pax_brl": 1256.89,
                "airline": "LATAM",
                "stops": 0,
                "departure_at": datetime(2027, 2, 5, 8),
                "departure_date": date(2027, 2, 5),
                "return_date": date(2027, 2, 9),
                "deeplink": "https://ex.com/v?a=1&b=2",
            }
            | (offer or {})
        )
    )
    return r, o


def test_has_price_dates_and_link():
    c = render_alert(*make(), "Preço caiu.", APP)
    for part in (c.text, c.html):
        assert "R$ 1.256,89" in part
        assert "sex, 05/02/2027" in part
        assert "ter, 09/02/2027" in part
        assert "4 dias" in part
        assert f"{APP}/rotas/5" in part
        assert "demonstração" not in part
    assert "https://ex.com/v?a=1&b=2" in c.text
    assert 'href="https://ex.com/v?a=1&amp;b=2"' in c.html
    assert c.subject == "✈️ CGH → CNF: R$ 1.256,89, ida 05/02"


def test_one_way_demo_and_unsafe_values():
    c = render_alert(
        *make(
            {"name": "<b>Férias</b>\nBcc: x@y.z"},
            {"source": "demo:kiwi", "return_date": None, "deeplink": "javascript:alert(1)"},
        ),
        "ok",
        APP,
    )
    assert "Volta" not in c.html and "somente ida" in c.html
    assert "demonstração" in c.html and "demonstração" in c.text
    assert "javascript:" not in c.html
    assert "<b>Férias" not in c.html
    assert "\n" not in c.subject


async def test_email_is_multipart(monkeypatch: pytest.MonkeyPatch):
    sent = []

    class FakeSMTP:
        def __init__(self, *a: Any, **k: Any) -> None: ...
        def __enter__(self):
            return self

        def __exit__(self, *a: Any) -> None: ...
        def send_message(self, msg: Any) -> None:
            sent.append(msg)

    monkeypatch.setattr("app.services.notifier.smtplib.SMTP", FakeSMTP)
    s = Settings(
        smtp_host="x", smtp_from="a@b.c", smtp_to="a@b.c", smtp_starttls=False, smtp_user=None
    )
    c = render_alert(*make(), "Preço caiu.", APP)
    await EmailNotifier(s).send(c.subject, c.text, c.html)
    assert [p.get_content_type() for p in sent[0].iter_parts()] == ["text/plain", "text/html"]
    body = list(sent[0].iter_parts())[1].get_content()
    assert body.isascii()
    assert "Ver hist&#243;rico no painel" in body


async def test_alert_flow_sends_best_offer(monkeypatch: pytest.MonkeyPatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.db import Base
    from app.models import Search
    from app.services.alerts import evaluate_and_notify

    sent: list[tuple[str, str, str | None]] = []

    class Fake(EmailNotifier):
        def is_configured(self) -> bool:
            return True

        async def send(self, subject: str, body: str, html: str | None = None) -> None:
            sent.append((subject, body, html))

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        extra = {
            "original_price": 1.0,
            "original_currency": "BRL",
            "arrival_at": datetime(2027, 2, 5, 9),
            "duration_minutes": 60,
            "cabin": "ECONOMY",
        }
        route, best = make({"target_price": 1300.0, "alert_channels": ["email"]}, extra)
        _, worse = make(None, extra | {"price_total_brl": 1999.0})
        search = Search(route=route, status="ok", best_price=1256.89)
        db.add_all([route, search])
        db.flush()
        for o in (worse, best):
            o.route_id, o.search_id = route.id, search.id
            db.add(o)
        alerts = await evaluate_and_notify(db, route, search, {"email": Fake()})
        assert [a.delivery for a in alerts] == [{"email": "enviado"}]
    assert "R$ 1.256,89" in sent[0][0]
    assert sent[0][2] and "R$ 1.999" not in sent[0][2]
