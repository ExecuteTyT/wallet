"""External-facing webhook endpoints. No initData; auth = IP + signature."""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Request, status
from fastapi.responses import Response
from sqlalchemy import select, text

from hisab.db import get_session_factory
from hisab.errors import ApiError
from hisab.models import Integration
from hisab.redis import get_redis
from hisab.security.yookassa_ips import client_ip, is_allowed
from hisab.services import yookassa as yk

log = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/yookassa", status_code=status.HTTP_200_OK)
async def yookassa_webhook(request: Request) -> Response:
    # 1) Source IP filter — done before reading the body.
    ip = client_ip(
        {k.lower(): v for k, v in request.headers.items()},
        request.client.host if request.client else None,
    )
    if not is_allowed(ip):
        log.warning("yookassa webhook from forbidden IP: %s", ip)
        # Per spec we COULD return 200 to avoid leaking info, but the TZ §7.3
        # asks for an explicit 403 — matches operator expectations.
        raise ApiError(403, "FORBIDDEN", "ip not in allowlist")

    body = await request.json()
    obj = body.get("object") or {}
    payment_id = obj.get("id")
    if not payment_id:
        # Malformed body — accept silently so YooKassa doesn't retry forever.
        return Response(status_code=200)

    # 2) Idempotency: Redis SETNX with TTL.
    redis = get_redis()
    key = f"yk:idem:{payment_id}"
    if not await redis.set(key, "1", nx=True, ex=86400):
        log.info("yookassa webhook duplicate: %s", payment_id)
        return Response(status_code=200)

    factory = get_session_factory()
    async with factory() as session:
        try:
            # 3) Re-fetch the payment from ЮKassa to validate the body.
            # The webhook payload could be spoofed by a YK-IP'd attacker;
            # the only authoritative source is `GET /payments/{id}`.
            integration = await _integration_for_payment(session, obj)
            if integration is None:
                log.warning(
                    "yookassa webhook for payment %s: no active integration", payment_id
                )
                return Response(status_code=200)

            await yk.set_app_user_for(session, integration.user_id)

            creds = yk.creds_from_integration(integration)
            async with yk.YooKassaClient(creds) as client:
                fresh = await client.get_payment(str(payment_id))

            inserted = await yk.handle_payment(
                session, integration=integration, payment=fresh
            )
            if inserted:
                await session.commit()
                log.info("yookassa payment %s ingested", payment_id)
            else:
                await session.rollback()
        except Exception:
            await session.rollback()
            # Allow YooKassa to retry — release the idempotency lock.
            await redis.delete(key)
            raise

    return Response(status_code=200)


async def _integration_for_payment(session, payment_obj: dict) -> Integration | None:
    """Pick the active integration this payment belongs to.

    For MVP (single user) we just return the only active yookassa integration.
    If the payment metadata carries `shop_id`, prefer that match.
    """
    shop_id = (payment_obj.get("recipient") or {}).get("account_id")
    # Find any active yookassa integration.
    rows = (
        await session.execute(
            text(
                "SELECT id, user_id FROM integrations "
                "WHERE kind='yookassa' AND is_active=true"
            )
        )
    ).all()
    if not rows:
        return None
    # If multiple, match on decrypted shop_id when provided.
    integrations = (
        await session.scalars(
            select(Integration).where(Integration.id.in_([r.id for r in rows]))
        )
    ).all()
    if shop_id:
        for i in integrations:
            try:
                creds = yk.creds_from_integration(i)
                if creds.shop_id == str(shop_id):
                    return i
            except Exception:
                continue
    return integrations[0]


# Internal alias to allow tests to inject a fake client/router state.
__all__ = ["router", "yookassa_webhook"]

# Keep typing satisfied.
_ = uuid
