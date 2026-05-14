"""arq worker entrypoint.

Cron jobs ride here (ЮKassa catchup nightly). One-off tasks can be enqueued
from the API process via `arq.connections.create_pool` + `.enqueue_job`.

Run with: `arq hisab.workers.arq_app.WorkerSettings`
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import ClassVar

from arq import cron
from arq.connections import RedisSettings

from hisab.config import get_settings
from hisab.db import get_session_factory
from hisab.services import yookassa as yk

log = logging.getLogger(__name__)


async def yookassa_catchup(_ctx: dict) -> None:
    """Pull payments missed since `last_sync_at` for every active integration.

    Safe to run hourly or daily — duplicates are caught by the DB UNIQUE on
    (user_id, source, external_id).
    """
    factory = get_session_factory()
    async with factory() as session:
        integrations = await yk.active_integrations(session)
        for integ in integrations:
            since = integ.last_sync_at or (datetime.now(UTC) - timedelta(days=2))
            try:
                await yk.set_app_user_for(session, integ.user_id)
                creds = yk.creds_from_integration(integ)
                async with yk.YooKassaClient(creds) as client:
                    payments = await client.list_payments_since(since)
                inserted = 0
                for p in payments:
                    if await yk.handle_payment(session, integration=integ, payment=p):
                        inserted += 1
                integ.last_sync_at = datetime.now(UTC)
                await session.flush()
                await session.commit()
                log.info(
                    "yookassa catchup integration=%s payments_total=%d inserted=%d",
                    integ.id,
                    len(payments),
                    inserted,
                )
            except Exception:
                await session.rollback()
                log.exception("yookassa catchup failed for integration %s", integ.id)


class WorkerSettings:
    """arq WorkerSettings."""

    cron_jobs: ClassVar = [
        cron(yookassa_catchup, hour={3}, minute={0}, run_at_startup=False),
    ]
    functions: ClassVar[list] = []

    @staticmethod
    def redis_settings() -> RedisSettings:
        return RedisSettings.from_dsn(get_settings().redis_url)
