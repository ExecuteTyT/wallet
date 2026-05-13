"""Categories uniqueness must include kind (income/expense share names).

Revision ID: 0004
Revises: 0003
Create Date: 2026-05-13
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_categories_user_name_parent")
    op.execute(
        "CREATE UNIQUE INDEX uq_categories_user_kind_name_parent "
        "ON categories(user_id, kind, name, "
        "COALESCE(parent_id, '00000000-0000-0000-0000-000000000000'::uuid))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_categories_user_kind_name_parent")
    op.execute(
        "CREATE UNIQUE INDEX uq_categories_user_name_parent "
        "ON categories(user_id, name, "
        "COALESCE(parent_id, '00000000-0000-0000-0000-000000000000'::uuid))"
    )
