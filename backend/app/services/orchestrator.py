"""Executa todos os providers em paralelo, com timeout, retry e backoff exponencial.

A falha de um provider nunca derruba a busca: o status de cada fonte é devolvido à parte.
"""

from __future__ import annotations

import asyncio
import contextlib
import random
import time
from dataclasses import dataclass, field
from typing import Any, Literal

from app.config import get_settings
from app.logging_setup import get_logger
from app.providers.base import (
    FlightProvider,
    Offer,
    ProviderNotConfigured,
    ProviderUnavailable,
    SearchQuery,
    registry,
)

log = get_logger(__name__)

Status = Literal["ok", "slow", "blocked", "error", "not_configured"]


@dataclass
class ProviderResult:
    name: str
    status: Status
    offers: list[Offer] = field(default_factory=list)
    elapsed_ms: int = 0
    error: str | None = None
    attempts: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "elapsed_ms": self.elapsed_ms,
            "offers": len(self.offers),
            "error": self.error,
            "attempts": self.attempts,
        }


def build_providers(names: list[str] | None = None) -> list[FlightProvider]:
    names = names if names is not None else get_settings().provider_names
    reg = registry()
    out: list[FlightProvider] = []
    for n in names:
        cls = reg.get(n)
        if cls is None:
            log.warning("unknown_provider", provider=n)
            continue
        out.append(cls())
    return out


async def _run_one(
    provider: FlightProvider,
    queries: list[SearchQuery],
    timeout_s: float,
    retries: int,
    backoff_s: float,
    slow_s: float,
) -> ProviderResult:
    start = time.perf_counter()
    if not provider.is_configured():
        return ProviderResult(provider.name, "not_configured", error="Chaves ausentes no .env")

    offers: list[Offer] = []
    errors: list[str] = []
    attempts = 0
    blocked = False
    for q in queries:
        for attempt in range(retries + 1):
            attempts += 1
            try:
                found = await asyncio.wait_for(
                    provider.search(q), timeout=provider.timeout_s or timeout_s
                )
                for o in found:
                    o.origin = o.origin or q.origin
                offers.extend(found)
                break
            except ProviderUnavailable as exc:
                blocked = True
                errors.append(str(exc))
                break
            except ProviderNotConfigured as exc:
                return ProviderResult(provider.name, "not_configured", error=str(exc))
            except Exception as exc:
                msg = "timeout" if isinstance(exc, TimeoutError) else f"{type(exc).__name__}: {exc}"
                log.warning(
                    "provider_attempt_failed",
                    provider=provider.name,
                    attempt=attempt + 1,
                    date=str(q.departure_date),
                    error=msg,
                )
                if attempt == retries:
                    errors.append(msg)
                else:
                    delay = backoff_s * (2**attempt) + random.uniform(0, backoff_s / 2)
                    await asyncio.sleep(delay)
        if blocked:
            break

    elapsed = time.perf_counter() - start
    per_query = elapsed / max(len(queries), 1)
    status: Status
    if blocked:
        status = "blocked"
    elif not offers and errors:
        status = "error"
    elif per_query > slow_s:
        status = "slow"
    else:
        status = "ok"
    return ProviderResult(
        provider.name,
        status,
        offers,
        elapsed_ms=int(elapsed * 1000),
        error="; ".join(dict.fromkeys(errors))[:500] or None,
        attempts=attempts,
    )


async def run_search(
    queries: list[SearchQuery], providers: list[FlightProvider] | None = None
) -> list[ProviderResult]:
    s = get_settings()
    providers = providers if providers is not None else build_providers()
    try:
        tasks = [
            _run_one(
                p,
                queries,
                s.provider_timeout_s,
                s.provider_max_retries,
                s.provider_backoff_base_s,
                s.provider_slow_threshold_s,
            )
            for p in providers
        ]
        gathered = await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        for p in providers:
            with contextlib.suppress(Exception):
                await p.aclose()

    results: list[ProviderResult] = []
    for p, r in zip(providers, gathered, strict=True):
        if isinstance(r, BaseException):
            results.append(ProviderResult(p.name, "error", error=repr(r)))
        else:
            results.append(r)
    for r in results:
        log.info(
            "provider_done",
            provider=r.name,
            status=r.status,
            offers=len(r.offers),
            elapsed_ms=r.elapsed_ms,
        )
    return results
