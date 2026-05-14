import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Fab } from "@/components/Fab";
import { fetchAccounts, fetchTransactions, queryKeys } from "@/lib/queries";
import { formatMoney } from "@/lib/format";
import Big from "big.js";

export function Dashboard({ firstName }: { firstName: string }) {
  const navigate = useNavigate();

  const { data: accounts } = useQuery({
    queryKey: queryKeys.accounts(),
    queryFn: () => fetchAccounts(),
  });
  const { data: recent } = useQuery({
    queryKey: queryKeys.transactions({ limit: 5 }),
    queryFn: () => fetchTransactions({ limit: 5 }),
  });

  const freeMoney = (accounts ?? [])
    .filter((a) => a.type === "asset")
    .reduce((acc, a) => acc.plus(a.current_balance), new Big(0))
    .minus(
      (accounts ?? [])
        .filter((a) => a.type === "envelope")
        .reduce((acc, a) => acc.plus(a.current_balance), new Big(0)),
    )
    .toFixed(2);

  return (
    <div className="flex min-h-full flex-col pb-20">
      <header className="flex items-center justify-between px-4 pt-4">
        <h1 className="text-xl font-semibold">Привет, {firstName} 👋</h1>
        <button onClick={() => navigate("/settings")} className="text-xl text-tg-hint">⚙️</button>
      </header>

      <section className="mx-4 mt-4 rounded-2xl bg-tg-secondaryBg p-4">
        <p className="text-sm text-tg-hint">Свободные деньги</p>
        <p className="mt-1 text-3xl font-semibold tabular-nums">{formatMoney(freeMoney)}</p>
      </section>

      <section className="mx-4 mt-3 flex gap-2">
        {(accounts ?? [])
          .filter((a) => a.type === "asset" && !a.is_archived)
          .map((a) => (
            <button
              key={a.id}
              onClick={() => navigate(`/accounts/${a.id}`)}
              className="flex-1 rounded-xl bg-tg-secondaryBg p-3 text-left active:bg-tg-secondaryBg/80"
            >
              <p className="text-xs text-tg-hint">{a.name}</p>
              <p className="mt-1 text-base font-medium tabular-nums">
                {formatMoney(a.current_balance)}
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

      <section className="mt-4 px-4">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Последние операции</h2>
          <button onClick={() => navigate("/transactions")} className="text-sm text-tg-link">Все →</button>
        </div>
        {recent && recent.items.length === 0 && (
          <p className="rounded-xl bg-tg-secondaryBg p-4 text-center text-sm text-tg-hint">
            Добавьте первую операцию кнопкой «+»
          </p>
        )}
        <ul className="divide-y divide-tg-hint/10">
          {(recent?.items ?? []).map((t) => (
            <li
              key={t.id}
              onClick={() => navigate(`/transactions/${t.id}`)}
              className="flex items-center justify-between py-3"
            >
              <div>
                <p className="text-sm font-medium">{t.description || t.type}</p>
                <p className="text-xs text-tg-hint">
                  {t.postings.find((p) => p.side === "credit")?.account_name}
                </p>
              </div>
              <span
                className={`text-sm font-medium tabular-nums ${
                  t.type === "expense" ? "text-red-500" : t.type === "income" ? "text-green-500" : ""
                }`}
              >
                {t.type === "expense" ? "−" : t.type === "income" ? "+" : ""}
                {formatMoney(t.amount)}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <Fab onClick={() => navigate("/add")} />
    </div>
  );
}
