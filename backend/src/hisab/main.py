from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from hisab import __version__
from hisab.api.v1 import (
    accounts,
    analytics,
    auth,
    categories,
    dashboard,
    export,
    goals,
    health,
    import_,
    integrations,
    projects,
    transactions,
    webhooks,
)
from hisab.config import get_settings
from hisab.errors import register_error_handlers
from hisab.observability import init_sentry


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )


def create_app() -> FastAPI:
    settings = get_settings()
    _configure_logging(settings.log_level)
    init_sentry()

    app = FastAPI(
        title="Hisab API",
        version=__version__,
        docs_url="/docs" if not settings.is_prod else None,
        redoc_url=None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(app)

    # Root for load balancer / Caddy.
    app.include_router(health.router)

    # Versioned v1.
    v1 = "/v1"
    app.include_router(health.router, prefix=v1)
    app.include_router(auth.router, prefix=v1)
    app.include_router(accounts.router, prefix=v1)
    app.include_router(categories.router, prefix=v1)
    app.include_router(projects.router, prefix=v1)
    app.include_router(transactions.router, prefix=v1)
    app.include_router(dashboard.router, prefix=v1)
    app.include_router(analytics.router, prefix=v1)
    app.include_router(goals.router, prefix=v1)
    app.include_router(integrations.router, prefix=v1)
    app.include_router(import_.router, prefix=v1)
    app.include_router(export.router, prefix=v1)
    # Webhooks live outside /v1 so external systems can call /webhooks/...
    app.include_router(webhooks.router)

    return app


app = create_app()
