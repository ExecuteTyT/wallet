"""triggers + RLS policies

Revision ID: 0002
Revises: 0001
Create Date: 2026-05-13
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- balance check trigger (deferred to commit so multi-step ops stay valid) ---
    op.execute(
        """
        CREATE OR REPLACE FUNCTION check_transaction_balance() RETURNS TRIGGER AS $$
        DECLARE
            v_tx     UUID := COALESCE(NEW.transaction_id, OLD.transaction_id);
            v_debit  NUMERIC(18,2);
            v_credit NUMERIC(18,2);
        BEGIN
            SELECT
                COALESCE(SUM(amount) FILTER (WHERE side='debit'),  0),
                COALESCE(SUM(amount) FILTER (WHERE side='credit'), 0)
            INTO v_debit, v_credit
            FROM postings WHERE transaction_id = v_tx;

            IF v_debit <> v_credit THEN
                RAISE EXCEPTION
                    'Transaction % unbalanced: debit=% credit=%', v_tx, v_debit, v_credit;
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER trg_check_balance
        AFTER INSERT OR UPDATE OR DELETE ON postings
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION check_transaction_balance();
        """
    )

    # --- recalc current_balance ---
    op.execute(
        """
        CREATE OR REPLACE FUNCTION recalc_account_balance() RETURNS TRIGGER AS $$
        DECLARE
            v_account UUID;
        BEGIN
            v_account := COALESCE(NEW.account_id, OLD.account_id);
            UPDATE accounts SET
                current_balance = opening_balance + (
                    SELECT COALESCE(SUM(CASE
                      WHEN p.side='debit'  AND a.type IN ('asset','expense','envelope') THEN  p.amount
                      WHEN p.side='credit' AND a.type IN ('asset','expense','envelope') THEN -p.amount
                      WHEN p.side='credit' AND a.type IN ('liability','equity','income') THEN  p.amount
                      WHEN p.side='debit'  AND a.type IN ('liability','equity','income') THEN -p.amount
                    END), 0)
                    FROM postings p
                    JOIN accounts a ON a.id = p.account_id
                    WHERE p.account_id = v_account
                ),
                updated_at = now()
            WHERE id = v_account;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_recalc_balance
        AFTER INSERT OR UPDATE OR DELETE ON postings
        FOR EACH ROW EXECUTE FUNCTION recalc_account_balance();
        """
    )

    # --- RLS ---
    rls_tables = [
        "users",
        "accounts",
        "categories",
        "projects",
        "transactions",
        "postings",
        "goals",
        "reconciliations",
        "integrations",
        "recurring_rules",
        "budgets",
        "import_batches",
    ]
    for t in rls_tables:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")

    # Users: row is self.
    op.execute(
        """
        CREATE POLICY p_user_self ON users
        USING (id = current_setting('app.user_id', true)::uuid)
        WITH CHECK (id = current_setting('app.user_id', true)::uuid)
        """
    )

    # User-owned tables: filter by user_id.
    user_owned = [
        "accounts",
        "categories",
        "projects",
        "transactions",
        "goals",
        "reconciliations",
        "integrations",
        "recurring_rules",
        "budgets",
        "import_batches",
    ]
    for t in user_owned:
        op.execute(
            f"""
            CREATE POLICY p_owned_{t} ON {t}
            USING (user_id = current_setting('app.user_id', true)::uuid)
            WITH CHECK (user_id = current_setting('app.user_id', true)::uuid)
            """
        )

    # Postings: ownership via parent transaction.
    op.execute(
        """
        CREATE POLICY p_postings_via_tx ON postings
        USING (EXISTS (SELECT 1 FROM transactions t
                       WHERE t.id = postings.transaction_id
                         AND t.user_id = current_setting('app.user_id', true)::uuid))
        WITH CHECK (EXISTS (SELECT 1 FROM transactions t
                            WHERE t.id = postings.transaction_id
                              AND t.user_id = current_setting('app.user_id', true)::uuid))
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_check_balance ON postings")
    op.execute("DROP FUNCTION IF EXISTS check_transaction_balance()")
    op.execute("DROP TRIGGER IF EXISTS trg_recalc_balance ON postings")
    op.execute("DROP FUNCTION IF EXISTS recalc_account_balance()")

    for t in [
        "users",
        "accounts",
        "categories",
        "projects",
        "transactions",
        "postings",
        "goals",
        "reconciliations",
        "integrations",
        "recurring_rules",
        "budgets",
        "import_batches",
    ]:
        op.execute(f"DROP POLICY IF EXISTS p_owned_{t} ON {t}")
        op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS p_user_self ON users")
    op.execute("DROP POLICY IF EXISTS p_postings_via_tx ON postings")
