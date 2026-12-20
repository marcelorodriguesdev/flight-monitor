"""Exportação do histórico de ofertas em CSV."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Offer

COLUMNS = [
    "coletado_em_utc",
    "fonte",
    "data_ida",
    "data_volta",
    "companhia",
    "voo",
    "partida",
    "chegada",
    "duracao_min",
    "escalas",
    "conexoes",
    "classe",
    "bagagem_inclusa",
    "preco_total_brl",
    "preco_por_passageiro_brl",
    "preco_original",
    "moeda_original",
    "cambio",
    "condicoes",
    "link",
]


def offers_csv(db: Session, route_id: int) -> Iterator[str]:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(COLUMNS)
    yield "\ufeff" + buf.getvalue()  # BOM para o Excel abrir em UTF-8
    stmt = (
        select(Offer)
        .where(Offer.route_id == route_id)
        .order_by(Offer.collected_at, Offer.price_total_brl)
        .execution_options(yield_per=500)
    )
    for o in db.scalars(stmt):
        buf.seek(0)
        buf.truncate()
        writer.writerow(
            [
                o.collected_at.isoformat(),
                o.source,
                o.departure_date.isoformat(),
                o.return_date.isoformat() if o.return_date else "",
                o.airline,
                o.flight_number or "",
                o.departure_at.isoformat(),
                o.arrival_at.isoformat(),
                o.duration_minutes,
                o.stops,
                " ".join(o.connections or []),
                o.cabin,
                "" if o.baggage_included is None else ("sim" if o.baggage_included else "não"),
                f"{o.price_total_brl:.2f}".replace(".", ","),
                f"{o.price_per_pax_brl:.2f}".replace(".", ","),
                f"{o.original_price:.2f}".replace(".", ","),
                o.original_currency,
                f"{o.fx_rate:.4f}".replace(".", ","),
                o.fare_conditions or "",
                o.deeplink or "",
            ]
        )
        yield buf.getvalue()
