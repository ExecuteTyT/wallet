import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import Big from "big.js";
import { Fab } from "@/components/Fab";
import { fetchGoals, queryKeys } from "@/lib/queries";
import { formatMoney } from "@/lib/format";

export function GoalsList() {
  const navigate = useNavigate();
  const { data: goals = [], isLoading } = useQuery({
    queryKey: queryKeys.goals(),
    queryFn: fetchGoals,
  });

  return (
    <div className="flex min-h-full flex-col pb-20">
      <header className="px-4 pt-4">
        <h1 className="text-lg font-semibold">Цели</h1>
      </header>

      {isLoading && <p className="px-4 py-6 text-center text-tg-hint">Загрузка…</p>}

      {!isLoading && goals.length === 0 && (
        <p className="mx-4 mt-6 rounded-xl bg-tg-secondaryBg p-6 text-center text-tg-hint">
          Пока нет целей. Добавьте первую кнопкой «+».
        </p>
      )}

      <ul className="mt-4 space-y-3 px-4">
        {goals.map((g) => {
          const pct = Math.max(
            0,
            Math.min(1, Number(new Big(g.current_balance).div(g.target_amount || 1))),
          );
          const accent = g.color ?? "#10b981";
          return (
            <li
              key={g.id}
              onClick={() => navigate(`/goals/${g.id}`)}
              className="cursor-pointer rounded-2xl bg-tg-secondaryBg p-4 active:bg-tg-secondaryBg/80"
            >
              <div className="flex items-center justify-between">
                <p className="text-base font-medium">
                  {g.icon ? `${g.icon} ` : ""}
                  {g.name}
                </p>
                <span
                  className={`text-xs ${
                    g.status === "completed" ? "text-green-500" : "text-tg-hint"
                  }`}
                >
                  {g.status === "completed" ? "✓ выполнено" : `${Math.round(pct * 100)}%`}
                </span>
              </div>
              <div className="mt-2 h-2 rounded-full bg-tg-bg">
                <div
                  className="h-2 rounded-full"
                  style={{ width: `${pct * 100}%`, backgroundColor: accent }}
                />
              </div>
              <p className="mt-2 text-xs text-tg-hint tabular-nums">
                {formatMoney(g.current_balance)} / {formatMoney(g.target_amount)}
              </p>
            </li>
          );
        })}
      </ul>

      <Fab onClick={() => navigate("/goals/new")} />
    </div>
  );
}
