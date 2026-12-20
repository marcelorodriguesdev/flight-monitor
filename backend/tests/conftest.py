import os
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import ClassVar

# Configuração isolada ANTES de importar o app.
_tmp = Path(tempfile.mkdtemp()) / "test.db"
os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{_tmp}",
        "SEED_DEMO": "false",
        "ENABLE_SCHEDULER": "false",
        "ENABLED_PROVIDERS": "demo",
        "LOG_JSON": "false",
        "PROVIDER_BACKOFF_BASE_S": "0.01",
        "AMADEUS_CLIENT_ID": "",
        "AMADEUS_CLIENT_SECRET": "",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import SessionLocal, engine  # noqa: E402
from app.models import Base  # noqa: E402


class StaticFx:
    """Câmbio fixo, sem rede."""

    rates: ClassVar[dict[str, float]] = {"BRL": 1.0, "USD": 5.0, "EUR": 6.0}

    async def rate_to_brl(self, currency: str) -> tuple[float, str]:
        if currency.upper() not in self.rates:
            raise ValueError(currency)
        return self.rates[currency.upper()], "static"


@pytest.fixture(autouse=True)
def _db() -> Iterator[None]:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as s:
        yield s


@pytest.fixture
def client() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def static_fx() -> StaticFx:
    return StaticFx()
