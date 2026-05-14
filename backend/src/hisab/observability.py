"""Sentry SDK init. No-op if `SENTRY_DSN_BACKEND` is empty."""

from __future__ import annotations

import logging
import os

log = logging.getLogger(__name__)


def init_sentry() -> None:
    dsn = os.getenv("SENTRY_DSN_BACKEND", "").strip()
    if not dsn:
        return
    try:
        import sentry_sdk
        from sentry_sdk.integrations.asyncio import AsyncioIntegration
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
    except ImportError:
        log.warning("sentry-sdk not installed; skipping Sentry init")
        return

    release = os.getenv("APP_RELEASE") or os.getenv("GIT_SHA")
    sentry_sdk.init(
        dsn=dsn,
        traces_sample_rate=0.1,
        send_default_pii=False,
        release=release,
        environment=os.getenv("APP_ENV", "dev"),
        integrations=[
            FastApiIntegration(transaction_style="endpoint"),
            AsyncioIntegration(),
            SqlalchemyIntegration(),
        ],
    )
    log.info("Sentry initialized (release=%s)", release)
