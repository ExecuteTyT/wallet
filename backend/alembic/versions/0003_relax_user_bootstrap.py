"""Allow bootstrap insert into users when app.user_id is not yet set.

Revision ID: 0003
Revises: 0002
Create Date: 2026-05-13
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DROP POLICY IF EXISTS p_user_self ON users")

    # SELECT: during bootstrap (app.user_id unset) allow read so we can
    # look up by tg_id; otherwise restrict to the owned row. Wrapping the
    # cast inside a NULL guard avoids `''::uuid` errors.
    op.execute(
        """
        CREATE POLICY p_user_read ON users
            FOR SELECT
            USING (
                NULLIF(current_setting('app.user_id', true), '') IS NULL
                OR id = NULLIF(current_setting('app.user_id', true), '')::uuid
            )
        """
    )
    op.execute(
        """
        CREATE POLICY p_user_modify ON users
            FOR UPDATE
            USING (id = NULLIF(current_setting('app.user_id', true), '')::uuid)
            WITH CHECK (id = NULLIF(current_setting('app.user_id', true), '')::uuid)
        """
    )
    op.execute(
        """
        CREATE POLICY p_user_delete ON users
            FOR DELETE
            USING (id = NULLIF(current_setting('app.user_id', true), '')::uuid)
        """
    )
    op.execute(
        """
        CREATE POLICY p_user_insert ON users
            FOR INSERT
            WITH CHECK (
                NULLIF(current_setting('app.user_id', true), '') IS NULL
                OR id = NULLIF(current_setting('app.user_id', true), '')::uuid
            )
        """
    )


def downgrade() -> None:
    for name in ("p_user_read", "p_user_modify", "p_user_delete", "p_user_insert"):
        op.execute(f"DROP POLICY IF EXISTS {name} ON users")
    op.execute(
        """
        CREATE POLICY p_user_self ON users
        USING (id = current_setting('app.user_id', true)::uuid)
        WITH CHECK (id = current_setting('app.user_id', true)::uuid)
        """
    )
