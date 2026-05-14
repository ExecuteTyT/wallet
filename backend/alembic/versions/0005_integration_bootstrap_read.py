"""Allow reading integrations when app.user_id is unset (webhook discovery).

Revision ID: 0005
Revises: 0004
Create Date: 2026-05-14
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # The /webhooks/yookassa endpoint must look up an integration before it
    # knows whose payment it is. The endpoint is gated by IP allowlist + Redis
    # idempotency; once the right integration is found we immediately scope
    # the session to its user. Until then we permit SELECT — never WRITE.
    op.execute("DROP POLICY IF EXISTS p_owned_integrations ON integrations")
    op.execute(
        """
        CREATE POLICY p_integrations_read ON integrations
            FOR SELECT
            USING (
                NULLIF(current_setting('app.user_id', true), '') IS NULL
                OR user_id = NULLIF(current_setting('app.user_id', true), '')::uuid
            )
        """
    )
    op.execute(
        """
        CREATE POLICY p_integrations_modify ON integrations
            FOR UPDATE
            USING (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
            WITH CHECK (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
        """
    )
    op.execute(
        """
        CREATE POLICY p_integrations_delete ON integrations
            FOR DELETE
            USING (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
        """
    )
    op.execute(
        """
        CREATE POLICY p_integrations_insert ON integrations
            FOR INSERT
            WITH CHECK (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
        """
    )


def downgrade() -> None:
    for name in (
        "p_integrations_read",
        "p_integrations_modify",
        "p_integrations_delete",
        "p_integrations_insert",
    ):
        op.execute(f"DROP POLICY IF EXISTS {name} ON integrations")
    op.execute(
        """
        CREATE POLICY p_owned_integrations ON integrations
            USING (user_id = current_setting('app.user_id', true)::uuid)
            WITH CHECK (user_id = current_setting('app.user_id', true)::uuid)
        """
    )
