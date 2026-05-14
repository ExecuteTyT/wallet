"""init schema: enums, tables, indexes

Revision ID: 0001
Revises:
Create Date: 2026-05-13
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- extensions ---
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "btree_gist"')

    # --- enums (raw SQL: SQLAlchemy ENUM + autogenerate is finicky) ---
    op.execute(
        """
        CREATE TYPE account_type AS ENUM
            ('asset', 'liability', 'equity', 'income', 'expense', 'envelope');
        """
    )
    op.execute(
        """
        CREATE TYPE account_subtype AS ENUM
            ('bank', 'cash', 'card', 'debt_owed_to_me', 'debt_i_owe', 'goal', 'category');
        """
    )
    op.execute(
        """
        CREATE TYPE tx_type AS ENUM
            ('expense', 'income', 'transfer', 'adjustment', 'goal_topup', 'debt_payment');
        """
    )
    op.execute(
        """
        CREATE TYPE tx_source AS ENUM
            ('manual', 'yookassa', 'import_csv', 'import_pdf', 'reconciliation', 'recurring');
        """
    )
    op.execute("CREATE TYPE posting_side AS ENUM ('debit', 'credit')")
    op.execute("CREATE TYPE goal_status AS ENUM ('active', 'completed', 'cancelled')")

    # --- users ---
    op.execute(
        """
        CREATE TABLE users (
            id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tg_id         BIGINT UNIQUE NOT NULL,
            tg_username   TEXT,
            first_name    TEXT,
            last_name     TEXT,
            language_code TEXT DEFAULT 'ru',
            is_premium    BOOLEAN NOT NULL DEFAULT FALSE,
            settings      JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.create_index("idx_users_tg_id", "users", ["tg_id"])

    # --- projects ---
    op.execute(
        """
        CREATE TABLE projects (
            id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            code       TEXT NOT NULL,
            name       TEXT NOT NULL,
            color      TEXT DEFAULT '#3b82f6',
            icon       TEXT,
            is_active  BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (user_id, code)
        )
        """
    )

    # --- categories ---
    op.execute(
        """
        CREATE TABLE categories (
            id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            parent_id   UUID REFERENCES categories(id) ON DELETE SET NULL,
            name        TEXT NOT NULL,
            kind        account_type NOT NULL CHECK (kind IN ('income','expense')),
            icon        TEXT,
            color       TEXT DEFAULT '#64748b',
            is_archived BOOLEAN NOT NULL DEFAULT FALSE,
            sort_order  INT NOT NULL DEFAULT 0,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    # Partial unique because parent_id can be NULL (and NULL != NULL in unique).
    op.execute(
        "CREATE UNIQUE INDEX uq_categories_user_name_parent "
        "ON categories(user_id, name, COALESCE(parent_id, '00000000-0000-0000-0000-000000000000'::uuid))"
    )
    op.create_index("idx_categories_user", "categories", ["user_id"])

    # --- accounts ---
    op.execute(
        """
        CREATE TABLE accounts (
            id               UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name             TEXT NOT NULL,
            type             account_type NOT NULL,
            subtype          account_subtype,
            category_id      UUID REFERENCES categories(id) ON DELETE SET NULL,
            currency         CHAR(3) NOT NULL DEFAULT 'RUB',
            opening_balance  NUMERIC(18,2) NOT NULL DEFAULT 0,
            current_balance  NUMERIC(18,2) NOT NULL DEFAULT 0,
            goal_id          UUID,
            counterparty     TEXT,
            is_archived      BOOLEAN NOT NULL DEFAULT FALSE,
            sort_order       INT NOT NULL DEFAULT 0,
            created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.create_index("idx_accounts_user_type", "accounts", ["user_id", "type"])

    # --- transactions ---
    op.execute(
        """
        CREATE TABLE transactions (
            id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            type         tx_type NOT NULL,
            source       tx_source NOT NULL DEFAULT 'manual',
            amount       NUMERIC(18,2) NOT NULL CHECK (amount > 0),
            currency     CHAR(3) NOT NULL DEFAULT 'RUB',
            occurred_at  TIMESTAMPTZ NOT NULL,
            description  TEXT,
            project_id   UUID REFERENCES projects(id) ON DELETE SET NULL,
            counterparty TEXT,
            external_id  TEXT,
            metadata     JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (user_id, source, external_id)
        )
        """
    )
    op.create_index("idx_tx_user_date", "transactions", ["user_id", sa.text("occurred_at DESC")])
    op.execute(
        "CREATE INDEX idx_tx_project ON transactions(project_id) WHERE project_id IS NOT NULL"
    )

    # --- postings ---
    op.execute(
        """
        CREATE TABLE postings (
            id             UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            transaction_id UUID NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
            account_id     UUID NOT NULL REFERENCES accounts(id) ON DELETE RESTRICT,
            side           posting_side NOT NULL,
            amount         NUMERIC(18,2) NOT NULL CHECK (amount > 0),
            created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.create_index("idx_postings_tx", "postings", ["transaction_id"])
    op.create_index("idx_postings_account", "postings", ["account_id"])

    # --- goals ---
    op.execute(
        """
        CREATE TABLE goals (
            id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id             UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            envelope_account_id UUID NOT NULL REFERENCES accounts(id) ON DELETE RESTRICT,
            name                TEXT NOT NULL,
            target_amount       NUMERIC(18,2) NOT NULL CHECK (target_amount > 0),
            target_date         DATE,
            status              goal_status NOT NULL DEFAULT 'active',
            icon                TEXT,
            color               TEXT DEFAULT '#10b981',
            created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "ALTER TABLE accounts ADD CONSTRAINT fk_accounts_goal "
        "FOREIGN KEY (goal_id) REFERENCES goals(id) ON DELETE SET NULL"
    )

    # --- recurring_rules (no UI in MVP, reserved) ---
    op.execute(
        """
        CREATE TABLE recurring_rules (
            id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name        TEXT NOT NULL,
            template    JSONB NOT NULL,
            rrule       TEXT NOT NULL,
            next_run_at TIMESTAMPTZ,
            is_active   BOOLEAN NOT NULL DEFAULT TRUE,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    # --- budgets (reserved) ---
    op.execute(
        """
        CREATE TABLE budgets (
            id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            category_id  UUID NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
            period       TEXT NOT NULL,
            limit_amount NUMERIC(18,2) NOT NULL,
            starts_on    DATE NOT NULL,
            created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    # --- reconciliations ---
    op.execute(
        """
        CREATE TABLE reconciliations (
            id               UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            account_id       UUID NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            expected         NUMERIC(18,2) NOT NULL,
            actual           NUMERIC(18,2) NOT NULL,
            delta            NUMERIC(18,2) GENERATED ALWAYS AS (actual - expected) STORED,
            adjustment_tx_id UUID REFERENCES transactions(id) ON DELETE SET NULL,
            note             TEXT,
            created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    # --- import_batches ---
    op.execute(
        """
        CREATE TABLE import_batches (
            id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            account_id    UUID NOT NULL REFERENCES accounts(id),
            filename      TEXT NOT NULL,
            rows_total    INT NOT NULL,
            rows_imported INT NOT NULL,
            rows_skipped  INT NOT NULL,
            created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    # --- integrations (ЮKassa creds, encrypted) ---
    op.execute(
        """
        CREATE TABLE integrations (
            id               UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind             TEXT NOT NULL,
            config_encrypted BYTEA NOT NULL,
            project_id       UUID REFERENCES projects(id),
            target_account_id UUID REFERENCES accounts(id),
            is_active        BOOLEAN NOT NULL DEFAULT TRUE,
            last_sync_at     TIMESTAMPTZ,
            created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS integrations")
    op.execute("DROP TABLE IF EXISTS import_batches")
    op.execute("DROP TABLE IF EXISTS reconciliations")
    op.execute("DROP TABLE IF EXISTS budgets")
    op.execute("DROP TABLE IF EXISTS recurring_rules")
    op.execute("ALTER TABLE accounts DROP CONSTRAINT IF EXISTS fk_accounts_goal")
    op.execute("DROP TABLE IF EXISTS goals")
    op.execute("DROP TABLE IF EXISTS postings")
    op.execute("DROP TABLE IF EXISTS transactions")
    op.execute("DROP TABLE IF EXISTS accounts")
    op.execute("DROP TABLE IF EXISTS categories")
    op.execute("DROP TABLE IF EXISTS projects")
    op.execute("DROP TABLE IF EXISTS users")
    for t in (
        "goal_status",
        "posting_side",
        "tx_source",
        "tx_type",
        "account_subtype",
        "account_type",
    ):
        op.execute(f"DROP TYPE IF EXISTS {t}")
