"""Agendador (APScheduler, em processo). Um job por rota ativa.

Frequências: 1x/dia (08h), 2x/dia (08h e 20h), 4x/dia (02h, 08h, 14h, 20h) no fuso
SCHEDULER_TIMEZONE, com jitter para não disparar tudo no mesmo segundo.
"""

from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.logging_setup import get_logger
from app.models import Route
from app.services.runner import run_route

log = get_logger(__name__)

HOURS: dict[int, str] = {1: "8", 2: "8,20", 4: "2,8,14,20"}
TZ = get_settings().scheduler_timezone

scheduler = AsyncIOScheduler(timezone=TZ)


def job_id(route_id: int) -> str:
    return f"route-{route_id}"


def trigger_for(frequency: int) -> CronTrigger:
    return CronTrigger(hour=HOURS.get(frequency, HOURS[2]), minute=0, jitter=300, timezone=TZ)


def schedule_route(route: Route) -> None:
    unschedule_route(route.id)
    if not route.active:
        return
    scheduler.add_job(
        run_route,
        trigger=trigger_for(route.frequency_per_day),
        args=[route.id, "schedule"],
        id=job_id(route.id),
        replace_existing=True,
        coalesce=True,
        max_instances=1,
        misfire_grace_time=3600,
    )
    log.info("route_scheduled", route_id=route.id, frequency=route.frequency_per_day)


def unschedule_route(route_id: int) -> None:
    if scheduler.get_job(job_id(route_id)):
        scheduler.remove_job(job_id(route_id))


def next_run(route_id: int) -> str | None:
    job = scheduler.get_job(job_id(route_id))
    return job.next_run_time.isoformat() if job and job.next_run_time else None


def start_scheduler() -> None:
    with SessionLocal() as db:
        for route in db.scalars(select(Route).where(Route.active.is_(True))):
            schedule_route(route)
    if not scheduler.running:
        scheduler.start()
    log.info("scheduler_started", jobs=len(scheduler.get_jobs()), timezone=TZ)


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
