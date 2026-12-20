"""Aplicação FastAPI. OpenAPI em /docs."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import meta, routes
from app.config import get_settings
from app.db import SessionLocal
from app.jobs.scheduler import start_scheduler, stop_scheduler
from app.logging_setup import configure_logging, get_logger
from app.services.seed import seed

settings = get_settings()
configure_logging(settings.log_level, settings.log_json)
log = get_logger("app")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if settings.seed_demo:
        with SessionLocal() as db:
            created = await seed(db)
            if created:
                log.info("demo_seed_created", routes=created)
    if settings.enable_scheduler:
        start_scheduler()
    log.info("startup", providers=settings.provider_names)
    yield
    stop_scheduler()


app = FastAPI(
    title="Monitor de Passagens Aéreas",
    version="0.1.0",
    description="Monitora preços de rotas aéreas, guarda histórico, compara e envia alertas.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(meta.router)
app.include_router(routes.router)
