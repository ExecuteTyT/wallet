import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router-dom";
import Big from "big.js";
import {
  fetchAccount,
  fetchCategories,
  queryKeys,
  reconcileAccount,
} from "@/lib/queries";
import { formatMoney } from "@/lib/format";
import { useBackButton } from "@/hooks/useBackButton";
import { useMainButton } from "@/hooks/useMainButton";
import { haptic } from "@/lib/telegram";
import type { UUID } from "@/lib/types";

export function ReconcileAccount() {
  const { id = "" } = useParams<{ id: UUID }>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  useBackButton(() => navigate(-1));

  const accQ = useQuery({
    queryKey: queryKeys.account(id),
    queryFn: () => fetchAccount(id),
    enabled: Boolean(id),
  });
  const expenseQ = useQuery({
    queryKey: queryKeys.categories("expense"),
    queryFn: () => fetchCategories("expense"),
  });
  const incomeQ = useQuery({
    queryKey: queryKeys.categories("income"),
    queryFn: () => fetchCategories("income"),
  });

  const [actual, setActual] = useState("");
  const [categoryId, setCategoryId] = useState<UUID | "">("");
  const [note, setNote] = useState("");

  const expected = useMemo(
    () => (accQ.data ? new Big(accQ.data.current_balance) : null),
    [accQ.data],
  );
  const delta = useMemo(() => {
    if (!expected || !actual) return null;
    try {
      return new Big(actual.replace(",", ".")).minus(expected);
    } catch {
      return null;
    }
  }, [expected, actual]);

  const cats = delta && delta.gt(0) ? incomeQ.data ?? [] : expenseQ.data ?? [];

  const valid = useMemo(() => {
    if (!expected || !actual) return false;
    const a = Number(actual.replace(",", "."));
    if (!Number.isFinite(a) || a < 0) return false;
    if (delta && !delta.eq(0) && !categoryId) return false;
    return true;
  }, [expected, actual, delta, categoryId]);

  const mutate = useMutation({
    mutationFn: () =>
      reconcileAccount(id, {
        actual: actual.replace(",", "."),
        delta_category_id: categoryId || null,
        note: note || null,
      }),
    onSuccess: async () => {
      haptic("medium");
      await qc.invalidateQueries({ queryKey: queryKeys.account(id) });
      await qc.invalidateQueries({ queryKey: queryKeys.accounts() });
      await qc.invalidateQueries({ queryKey: ["transactions"] });
      navigate(`/accounts/${id}`, { replace: true });
    },
  });

  useMainButton({
    text: "Сверить",
    enabled: valid && !mutate.isPending,
    onClick: () => mutate.mutate(),
  });

  if (accQ.isLoading || !accQ.data)
    return <p className="p-6 text-tg-hint">Загрузка…</p>;
  const acc = accQ.data;

  return (
    <div className="flex min-h-full flex-col px-4 pt-4 pb-24">
      <h1 className="text-lg font-semibold">Сверка</h1>
      <p className="mt-1 text-sm text-tg-hint">
        {acc.name}: ожидаемый остаток{" "}
        <span className="font-medium tabular-nums">{formatMoney(acc.current_balance)}</span>
      </p>

      <section className="mt-4 space-y-3 rounded-xl bg-tg-secondaryBg p-4">
        <div>
          <label className="text-xs text-tg-hint">Фактический остаток</label>
          <input
            type="number"
            inputMode="decimal"
            step="0.01"
            min="0"
            value={actual}
            onChange={(e) => setActual(e.target.value)}
            placeholder={String(acc.current_balance)}
            className="mt-1 w-full bg-transparent text-2xl font-semibold tabular-nums outline-none"
            autoFocus
          />
        </div>
        {delta !== null && !delta.eq(0) && (
          <div className="text-sm">
            <span className="text-tg-hint">Расхождение: </span>
            <span
              className={`font-semibold tabular-nums ${
                delta.gt(0) ? "text-green-500" : "text-red-500"
              }`}
            >
              {delta.gt(0) ? "+" : ""}
              {formatMoney(delta.toString())}
            </span>
          </div>
        )}
        {delta !== null && !delta.eq(0) && (
          <div>
            <label className="text-xs text-tg-hint">
              Зачислить разницу как {delta.gt(0) ? "доход" : "расход"}
            </label>
            <select
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value as UUID)}
              className="mt-1 w-full bg-transparent text-base outline-none"
            >
              <option value="">— выбрать —</option>
              {cats
                .filter((c) => !c.is_archived)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
            </select>
          </div>
        )}
        <div>
          <label className="text-xs text-tg-hint">Комментарий (опц.)</label>
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="сверка с банком на 14.05"
            className="mt-1 w-full bg-transparent text-base outline-none"
          />
        </div>
      </section>

      {mutate.isError && (
        <p className="mt-3 text-xs text-red-500">
          {(mutate.error as Error).message}
        </p>
      )}
    </div>
  );
}
