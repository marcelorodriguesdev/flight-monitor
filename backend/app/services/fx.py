"""Câmbio do dia para normalizar preços em BRL (Frankfurter/BCE, sem chave).

Cache em memória por (moeda, dia). Em caso de falha usa FX_FALLBACK_RATES do .env.
"""

from __future__ import annotations

from datetime import date

import httpx

from app.config import get_settings
from app.logging_setup import get_logger

log = get_logger(__name__)


class FxService:
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client
        self._cache: dict[tuple[str, date], tuple[float, str]] = {}

    async def rate_to_brl(self, currency: str) -> tuple[float, str]:
        """Retorna (taxa, origem) onde taxa = quantos BRL vale 1 unidade da moeda."""
        cur = currency.upper()
        if cur == "BRL":
            return 1.0, "identity"
        key = (cur, date.today())
        if key in self._cache:
            return self._cache[key]
        settings = get_settings()
        try:
            client = self._client or httpx.AsyncClient(timeout=8)
            try:
                resp = await client.get(settings.fx_api_url, params={"from": cur, "to": "BRL"})
                resp.raise_for_status()
                value = (float(resp.json()["rates"]["BRL"]), "frankfurter")
            finally:
                if self._client is None:
                    await client.aclose()
        except Exception as exc:  # rede fora, moeda desconhecida etc.
            fallback = settings.fallback_rates.get(cur)
            if fallback is None:
                raise ValueError(f"Sem câmbio para {cur}") from exc
            log.warning("fx_fallback", currency=cur, error=str(exc))
            value = (fallback, "fallback")
        self._cache[key] = value
        return value


fx_service = FxService()
