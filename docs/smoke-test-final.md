# Final smoke test — §1.3 acceptance checklist

Run this end-to-end before declaring the MVP done. Each criterion maps to
a test step. Date the file when passed.

| # | Criterion | Steps |
|---|---|---|
| 1 | Mini App opens ≤ 2s on 3G | Open bot from cold cache on a throttled connection; observe `<2s` to first paint. |
| 2 | Create expense in ≤ 3 taps | FAB → 350 → Продукты → MainButton. Count taps including amount input. |
| 3 | Dashboard fields correct | Add 3 incomes + 5 expenses; verify `free_money`, `month.income/expense/save_rate` against hand-calc. |
| 4 | ЮKassa webhook ≤ 10s | In ЮKassa test panel, create a 1₽ payment. Watch `docker compose logs api`; expect "yookassa payment …  ingested" in <10s. |
| 5 | Import 200 rows ≤ 30s | Generate a 200-line CSV, run import → assert wall-clock <30s and `imported == 200`. Re-import same file → `skipped == 200`. |
| 6 | Reconcile creates adjustment | Set ПСБ balance to ≠ current via reconcile UI with delta_category="Прочее". Verify adjustment tx in feed + `current_balance` matches actual. |
| 7 | Export CSV/JSON works | Settings → Скачать всё → unzip → confirm 7 CSVs + README.txt. Row counts match SQL. |
| 8 | Dashboard aggregates ↔ manual SUM | Run the SQL in `docs/dr.md` step 4 plus `SELECT current_balance FROM accounts`; assert parity. |
| 9 | ∑debits = ∑credits | DB trigger enforces; verify with the SQL from §1.3 dr.md step 4. |
| 10 | 7 days stable use | Daily use for 7 days; no Sentry alerts, no manual intervention. |

## Passed:

```
date: ___________
operator: ___________
notes: ___________
```
