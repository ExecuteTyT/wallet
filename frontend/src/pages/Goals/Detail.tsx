import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router-dom";
import Big from "big.js";
import { GoalProgressRing } from "@/components/GoalProgressRing";
import {
  deleteGoal,
  fetchAccounts,
  fetchGoal,
  fetchGoalProgress,
  queryKeys,
  topupGoal,
  withdrawGoal,
} from "@/lib/queries";
import { formatMoney } from "@/lib/format";
import { useBackButton } from "@/hooks/useBackButton";
import { getWebApp, haptic } from "@/lib/telegram";
import type { UUID } from "@/lib/types";

type Sheet = "topup" | "withdraw" | null;

export function GoalDetail() {
  const { id = "" } = useParams<{ id: UUID }>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  useBackButton(() => navigate(-1));

  const goalQ = useQuery({
    queryKey: queryKeys.goal(id),
    queryFn: () => fetchGoal(id),
    enabled: Boolean(id),
  });
  const progressQ = useQuery({
    queryKey: queryKeys.goalProgress(id),
    queryFn: () => fetchGoalProgress(id),
    enabled: Boolean(id),
  });
  const accountsQ = useQuery({
    queryKey: queryKeys.accounts(),
    queryFn: () => fetchAccounts(),
  });

  const [sheet, setSheet] = useState<Sheet>(null);

  const del = useMutation({
    mutationFn: () => deleteGoal(id),
    onSuccess: async () => {
      haptic("medium");
      await qc.invalidateQueries({ queryKey: queryKeys.goals() });
      navigate(-1);
    },
  });

  const confirmDelete = () => {
    const wa = getWebApp();
    if (wa) {
      wa.showPopup(
        {
          title: "Удалить цель?",
          message: "Сначала верните средства из конверта на счёт.",
          buttons: [
            { id: "ok", type: "destructive", text: "Удалить" },
            { id: "cancel", type: "cancel" },
          ],
        },
        (btnId) => btnId === "ok" && del.mutate(),
      );
    } else if (confirm("Удалить цель?")) {
      del.mutate();
    }
  };

  if (goalQ.isLoading) return <p className="p-6 text-tg-hint">Загрузка…</p>;
  if (!goalQ.data) return <p className="p-6 text-red-500">Цель не найдена</p>;
  const g = goalQ.data;
  const p = progressQ.data;
  const pct = p ? Number(new Big(p.percent)) : 0;
  const accent = g.color ?? "#10b981";

  const assets = (accountsQ.data ?? []).filter(
    (a) => a.type === "asset" && !a.is_archived,
  );

  return (
    <div className="flex min-h-full flex-col pb-20">
      <header className="px-4 pt-4 text-center">
        <p className="text-sm text-tg-hint">
          {g.icon ? `${g.icon} ` : ""}
          {g.name}
        </p>
        <div className="mt-4 flex justify-center">
          <GoalProgressRing percent={pct} color={accent} size={160} />
        </div>
        <p className="mt-3 text-2xl font-semibold tabular-nums">
          {formatMoney(g.current_balance)}
        </p>
        <p className="text-xs text-tg-hint">из {formatMoney(g.target_amount)}</p>
        {p?.eta_months && p.eta_months > 0 && (
          <p className="mt-2 text-xs text-tg-hint">
            ETA: ~{p.eta_months} мес. при темпе {formatMoney(p.avg_monthly)}/мес
          </p>
        )}
        {g.status === "completed" && (
          <p className="mt-2 text-sm font-medium text-green-500">✓ цель достигнута</p>
        )}
      </header>

      <div className="mx-4 mt-6 flex gap-2">
        <button
          onClick={() => setSheet("topup")}
          className="flex-1 rounded-xl bg-tg-button py-3 text-sm font-semibold text-tg-buttonText"
          disabled={g.status === "completed"}
        >
          Пополнить
        </button>
        <button
          onClick={() => setSheet("withdraw")}
          className="flex-1 rounded-xl bg-tg-secondaryBg py-3 text-sm font-medium"
          disabled={Number(g.current_balance) <= 0}
        >
          Снять
        </button>
      </div>

      <div className="mx-4 mt-3">
        <button
          onClick={confirmDelete}
          disabled={del.isPending}
          className="w-full rounded-xl bg-red-500/10 py-3 text-sm font-medium text-red-500 disabled:opacity-50"
        >
          Удалить цель
        </button>
      </div>

      {sheet && (
        <MoveSheet
          mode={sheet}
          goalId={id}
          assets={assets}
          onDone={() => setSheet(null)}
        />
      )}
    </div>
  );
}

function MoveSheet({
  mode,
  goalId,
  assets,
  onDone,
}: {
  mode: "topup" | "withdraw";
  goalId: UUID;
  assets: { id: UUID; name: string }[];
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const [amount, setAmount] = useState("");
  const [accountId, setAccountId] = useState<UUID | "">(assets[0]?.id ?? "");
  const mutate = useMutation({
    mutationFn: () => {
      if (mode === "topup")
        return topupGoal(goalId, { amount, from_account_id: accountId as UUID });
      return withdrawGoal(goalId, { amount, to_account_id: accountId as UUID });
    },
    onSuccess: async () => {
      haptic("medium");
      await qc.invalidateQueries({ queryKey: queryKeys.goal(goalId) });
      await qc.invalidateQueries({ queryKey: queryKeys.goalProgress(goalId) });
      await qc.invalidateQueries({ queryKey: queryKeys.goals() });
      await qc.invalidateQueries({ queryKey: queryKeys.accounts() });
      await qc.invalidateQueries({ queryKey: ["transactions"] });
      onDone();
    },
  });

  const valid = Number(amount.replace(",", ".")) > 0 && accountId;

  return (
    <div className="fixed inset-0 z-30 flex items-end bg-black/40">
      <div className="w-full rounded-t-2xl bg-tg-bg p-4">
        <div className="mx-auto mb-3 h-1 w-10 rounded-full bg-tg-hint/30" />
        <h2 className="text-base font-semibold">
          {mode === "topup" ? "Пополнить цель" : "Снять с цели"}
        </h2>
        <label className="mt-4 block">
          <span className="text-xs text-tg-hint">Сумма</span>
          <input
            type="number"
            inputMode="decimal"
            step="0.01"
            min="0"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="0"
            className="mt-1 w-full bg-transparent text-2xl font-semibold tabular-nums outline-none"
            autoFocus
          />
        </label>
        <label className="mt-4 block">
          <span className="text-xs text-tg-hint">
            {mode === "topup" ? "Со счёта" : "На счёт"}
          </span>
          <select
            value={accountId}
            onChange={(e) => setAccountId(e.target.value)}
            className="mt-1 w-full bg-transparent text-base outline-none"
          >
            {assets.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
        <div className="mt-6 flex gap-2">
          <button
            onClick={onDone}
            className="flex-1 rounded-xl bg-tg-secondaryBg py-3 text-sm"
          >
            Отмена
          </button>
          <button
            onClick={() => mutate.mutate()}
            disabled={!valid || mutate.isPending}
            className="flex-1 rounded-xl bg-tg-button py-3 text-sm font-semibold text-tg-buttonText disabled:opacity-50"
          >
            {mutate.isPending ? "…" : "OK"}
          </button>
        </div>
        {mutate.isError && (
          <p className="mt-2 text-xs text-red-500">
            {(mutate.error as Error).message}
          </p>
        )}
      </div>
    </div>
  );
}
