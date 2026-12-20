"""Importa todos os providers para que se registrem automaticamente."""

import importlib
import pkgutil

from app.providers.base import FlightProvider, Offer, SearchQuery, registry


def load_all() -> None:
    for mod in pkgutil.iter_modules(__path__):
        if mod.name != "base":
            importlib.import_module(f"{__name__}.{mod.name}")


load_all()

__all__ = ["FlightProvider", "Offer", "SearchQuery", "registry"]
