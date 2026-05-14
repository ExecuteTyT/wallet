import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import Big from "big.js";
import { Fab } from "@/components/Fab";
import { fetchDashboard, queryKeys } from "@/lib/queries";
import { formatMoney, dayLabel } from "@/lib/format";
import type { Transaction } from "@/lib/types";

function signed(t: Transaction): { sign: "+" | "−" | ""; cls: string } {
  if (t.type === "expense") return { sign: "−", cls: "text-red-500" };
  if (t.type === "income") return { sign: "+", cls: "text-green-500" };
  return { sign: "", cls: "text-tg-hint" };
}

export function Dashboard({ firstName }: { firstName: string }) {
  const navigate = useNavigate();
  const { data, isLoading } = useQuery({
    queryKey: queryKeys.dashboard(),
    queryFn: fetchDashboard,
  });

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center pb-20 text-tg-hint">
        Загрузка…
      </div>
    );
  }

  if (!data) {
    return (
      <div className="flex h-full items-center justify-center pb-20 text-red-500">
        Не удалось загрузить данные
      </div>
    );
  }

  const saveRatePct = Number(new Big(data.month.save_rate).times(100).toFixed(0));
  const assetCards = data.accounts.filter((a) => a.type === "asset" && !a.is_archived);

  return (
    <div className="flex min-h-full flex-col pb-20">
      <header className="flex items-center justify-between px-4 pt-4">
        <h1 className="text-xl font-semibold">Привет, {firstName} 👋</h1>
        <button
          onClick={() => navigate("/settings")}
          className="text-xl text-tg-hint"
          aria-label="Настройки"
        >
          ⚙️
        </button>
      </header>

      <section className="mx-4 mt-4 rounded-2xl bg-tg-secondaryBg p-4">
        <p className="text-sm text-tg-hint">Свободные деньги</p>
        <p className="mt-1 text-3xl font-semibold tabular-nums">
          {formatMoney(data.free_money)}
        </p>
      </section>

      <section className="mx-4 mt-3 grid grid-cols-3 gap-2 text-center">
        <Stat label="Доход мес." value={formatMoney(data.month.income)} cls="text-green-500" />
        <Stat label="Расход мес." value={formatMoney(data.month.expense)} cls="text-red-500" />
        <Stat label="Save rate" value={`${saveRatePct}%`} cls="" />
      </section>

      {assetCards.length > 0 && (
        <section className="mx-4 mt-3 flex gap-2 overflow-x-auto">
          {assetCards.map((a) => (
            <button
              key={a.id}
              onClick={() => navigate(`/accounts/${a.id}`)}
              className="min-w-[140px] flex-1 rounded-xl bg-tg-secondaryBg p-3 text-left active:bg-tg-secondaryBg/80"
            >
              <p className="text-xs text-tg-hint">{a.name}</p>
              <p className="mt-1 truncate text-base font-medium tabular-nums">
                {formatMoney(a.current_balance, a.currency)}
              </p>
            </button>
          ))}
          <button
            onClick={() => navigate("/accounts")}
            className="rounded-xl bg-tg-secondaryBg px-3 py-3 text-sm text-tg-link"
            aria-label="Все счета"
          >
            →
          </button>
        </section>
      )}

      <section className="mt-6 px-4">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Последние операции</h2>
          <button
            onClick={() => navigate("/transactions")}
            className="text-sm text-tg-link"
          >
            Все →
          </button>
        </div>
        {data.recent_transactions.length === 0 && (
          <p className="rounded-xl bg-tg-secondaryBg p-4 text-center text-sm text-tg-hint">
            Добавьте первую операцию кнопкой «+»
          </p>
        )}
        <ul className="divide-y divide-tg-hint/10">
          {data.recent_transactions.map((t) => {
            const { sign, cls } = signed(t);
            const debit = t.postings.find((p) => p.side === "debit");
            const credit = t.postings.find((p) => p.side === "credit");
            const subtitle =
              t.type === "transfer"
                ? `${credit?.account_name} → ${debit?.account_name}`
                : t.type === "expense"
                ? `${debit?.account_name}`
                : `${credit?.account_name}`;
            return (
              <li
                key={t.id}
                onClick={() => navigate(`/transactions/${t.id}`)}
                className="flex cursor-pointer items-center justify-between py-3"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">
                    {t.description ||
                      (t.type === "transfer"
                        ? "Перевод"
                        : t.type === "expense"
                        ? "Расход"
                        : t.type)}
                  </p>
                  <p className="truncate text-xs text-tg-hint">
                    {subtitle} · {dayLabel(t.occurred_at)}
                  </p>
                </div>
                <span className={`text-sm font-semibold tabular-nums ${cls}`}>
                  {sign}
                  {formatMoney(t.amount)}
                </span>
              </li>
            );
          })}
        </ul>
      </section>

      <Fab onClick={() => navigate("/add")} />
    </div>
  );
}

function Stat({ label, value, cls }: { label: string; value: string; cls: string }) {
  return (
    <div className="rounded-xl bg-tg-secondaryBg p-3">
      <p className="text-[11px] text-tg-hint">{label}</p>
      <p className={`mt-1 text-sm font-semibold tabular-nums ${cls}`}>{value}</p>
    </div>
  );
}
