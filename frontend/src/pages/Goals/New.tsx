import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { createGoal, queryKeys } from "@/lib/queries";
import { useBackButton } from "@/hooks/useBackButton";
import { useMainButton } from "@/hooks/useMainButton";
import { haptic } from "@/lib/telegram";
import { formatMoney } from "@/lib/format";

const ICONS = ["🚗", "🏠", "✈️", "🎓", "💍", "📱", "🛋️", "💼", "🎯"];

export function NewGoal() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  useBackButton(() => navigate(-1));

  const [name, setName] = useState("");
  const [target, setTarget] = useState("");
  const [icon, setIcon] = useState<string>("🎯");
  const [targetDate, setTargetDate] = useState("");

  const mutate = useMutation({
    mutationFn: () =>
      createGoal({
        name: name.trim(),
        target_amount: target.replace(",", "."),
        target_date: targetDate || null,
        icon,
      }),
    onSuccess: async (g) => {
      haptic("medium");
      await qc.invalidateQueries({ queryKey: queryKeys.goals() });
      await qc.invalidateQueries({ queryKey: queryKeys.accounts() });
      navigate(`/goals/${g.id}`, { replace: true });
    },
  });

  const valid = useMemo(() => {
    if (!name.trim()) return false;
    const v = Number(target.replace(",", "."));
    return Number.isFinite(v) && v > 0;
  }, [name, target]);

  useMainButton({
    text: "Создать цель",
    enabled: valid && !mutate.isPending,
    onClick: () => mutate.mutate(),
  });

  return (
    <div className="flex min-h-full flex-col pb-24 px-4 pt-4">
      <h1 className="text-lg font-semibold">Новая цель</h1>

      <section className="mt-4 space-y-3 rounded-xl bg-tg-secondaryBg p-4">
        <div>
          <label className="text-xs text-tg-hint">Название</label>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Например, Машина"
            className="mt-1 w-full bg-transparent text-base outline-none"
            autoFocus
          />
        </div>
        <div>
          <label className="text-xs text-tg-hint">Целевая сумма</label>
          <input
            type="number"
            inputMode="decimal"
            step="0.01"
            min="0"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            placeholder="0"
            className="mt-1 w-full bg-transparent text-2xl font-semibold tabular-nums outline-none"
          />
          {target && Number(target.replace(",", ".")) > 0 && (
            <p className="mt-1 text-xs text-tg-hint">
              {formatMoney(target.replace(",", "."))}
            </p>
          )}
        </div>
        <div>
          <label className="text-xs text-tg-hint">Дата цели (опц.)</label>
          <input
            type="date"
            value={targetDate}
            onChange={(e) => setTargetDate(e.target.value)}
            className="mt-1 w-full bg-transparent text-base outline-none"
          />
        </div>
        <div>
          <label className="text-xs text-tg-hint">Иконка</label>
          <div className="mt-2 flex flex-wrap gap-2">
            {ICONS.map((i) => (
              <button
                key={i}
                onClick={() => setIcon(i)}
                className={`flex h-10 w-10 items-center justify-center rounded-lg text-xl ${
                  icon === i ? "bg-tg-button" : "bg-tg-bg"
                }`}
              >
                {i}
              </button>
            ))}
          </div>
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
