"""Contrato comum a todas as fontes de preço.

Para adicionar uma fonte nova basta criar um arquivo em ``app/providers/`` com uma
subclasse de :class:`FlightProvider` decorada com ``@register_provider``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import ClassVar, Literal

import httpx
from pydantic import BaseModel, Field

Cabin = Literal["ECONOMY", "PREMIUM_ECONOMY", "BUSINESS", "FIRST"]


class SearchQuery(BaseModel):
    """Uma consulta concreta (uma data de ida, opcionalmente uma de volta)."""

    origin: str = Field(min_length=3, max_length=3)
    destination: str = Field(min_length=3, max_length=3)
    departure_date: date
    return_date: date | None = None
    adults: int = Field(default=1, ge=1, le=9)
    cabin: Cabin = "ECONOMY"
    max_stops: int | None = None
    currency: str = "BRL"


class Offer(BaseModel):
    """Oferta normalizada, como devolvida por um provider (preço na moeda original)."""

    source: str
    origin: str | None = None  # preenchido pelo orquestrador a partir da consulta
    price_total: float
    currency: str
    adults: int = 1
    airline: str
    flight_number: str | None = None
    departure_at: datetime
    arrival_at: datetime
    duration_minutes: int
    stops: int = 0
    connections: list[str] = Field(default_factory=list)
    cabin: str = "ECONOMY"
    baggage_included: bool | None = None
    fare_conditions: str | None = None
    deeplink: str | None = None
    departure_date: date
    return_date: date | None = None

    @property
    def price_per_pax(self) -> float:
        return round(self.price_total / max(self.adults, 1), 2)


class ProviderUnavailable(Exception):
    """A fonte recusou/bloqueou o acesso (robots.txt, CAPTCHA, 403...). Não tentar de novo."""


class ProviderNotConfigured(Exception):
    """Faltam chaves de API para a fonte."""


class FlightProvider(ABC):
    name: ClassVar[str]
    label: ClassVar[str]
    kind: ClassVar[Literal["api", "scraper", "demo"]] = "api"
    timeout_s: ClassVar[float | None] = None  # None => PROVIDER_TIMEOUT_S

    @abstractmethod
    def is_configured(self) -> bool:
        """True quando há credenciais/condições para rodar."""

    @abstractmethod
    async def search(self, query: SearchQuery) -> list[Offer]:
        """Executa a busca. Deve lançar exceção em caso de falha (o orquestrador trata)."""

    async def aclose(self) -> None:  # noqa: B027 - hook opcional
        """Libera recursos (clientes HTTP, browsers)."""


_REGISTRY: dict[str, type[FlightProvider]] = {}


def register_provider[P: type[FlightProvider]](cls: P) -> P:
    _REGISTRY[cls.name] = cls
    return cls


def registry() -> dict[str, type[FlightProvider]]:
    return dict(_REGISTRY)


def parse_iso_duration(value: str) -> int:
    """Converte 'PT2H35M' em minutos."""
    import re

    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?", value or "")
    if not m:
        return 0
    days, hours, minutes = (int(x) if x else 0 for x in m.groups())
    return days * 1440 + hours * 60 + minutes


class HttpProvider(FlightProvider):
    """Base para providers HTTP: cliente httpx criado sob demanda e fechado no fim."""

    base_url: ClassVar[str] = ""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client_obj = client

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client_obj is None:
            self._client_obj = httpx.AsyncClient(timeout=25, headers={"Accept": "application/json"})
        return self._client_obj

    async def aclose(self) -> None:
        if self._client_obj is not None:
            await self._client_obj.aclose()


def raise_for_access(status_code: int, source: str) -> None:
    """401/403/429 => fonte indisponível (não adianta insistir)."""
    if status_code in (401, 403):
        raise ProviderUnavailable(f"{source}: acesso negado ({status_code}); verifique a chave")
    if status_code == 429:
        raise ProviderUnavailable(f"{source}: limite de requisições atingido (429)")
