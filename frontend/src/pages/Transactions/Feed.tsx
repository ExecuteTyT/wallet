import { useInfiniteQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Fab } from "@/components/Fab";
import { fetchTransactions, queryKeys } from "@/lib/queries";
import { dayKey, dayLabel, formatMoney, fmtTime } from "@/lib/format";
import type { Transaction } from "@/lib/types";

const PAGE_SIZE = 20;

function signedAmount(t: Transaction): { sign: "+" | "−" | ""; cls: string } {
  if (t.type === "expense") return { sign: "−", cls: "text-red-500" };
  if (t.type === "income") return { sign: "+", cls: "text-green-500" };
  return { sign: "", cls: "text-tg-hint" };
}

function groupByDay(items: Transaction[]): Record<string, Transaction[]> {
  const groups: Record<string, Transaction[]> = {};
  for (const t of items) {
    const k = dayKey(t.occurred_at);
    (groups[k] ??= []).push(t);
  }
  return groups;
}

export function TransactionsFeed() {
  const navigate = useNavigate();

  const query = useInfiniteQuery({
    queryKey: queryKeys.transactions({ limit: PAGE_SIZE }),
    queryFn: ({ pageParam }) =>
      fetchTransactions({ limit: PAGE_SIZE, cursor: pageParam ?? null }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });

  const items = (query.data?.pages ?? []).flatMap((p) => p.items);
  const groups = groupByDay(items);
  const dayKeys = Object.keys(groups);

  return (
    <div className="flex min-h-full flex-col pb-20">
      <header className="sticky top-0 z-10 bg-tg-bg px-4 py-3">
        <h1 className="text-lg font-semibold">Операции</h1>
      </header>

      {query.isLoading && (
        <div className="px-4 py-6 text-center text-tg-hint">Загрузка…</div>
      )}

      {!query.isLoading && items.length === 0 && (
        <div className="mx-4 mt-6 rounded-xl bg-tg-secondaryBg p-6 text-center text-tg-hint">
          Пока нет операций.
        </div>
      )}

      {dayKeys.map((dk) => (
        <section key={dk} className="px-4">
          <h2 className="sticky top-12 z-[5] -mx-4 bg-tg-bg/95 px-4 py-2 text-xs uppercase tracking-wide text-tg-hint backdrop-blur">
            {dayLabel(groups[dk][0].occurred_at)}
          </h2>
          <ul className="divide-y divide-tg-hint/10">
            {groups[dk].map((t) => {
              const { sign, cls } = signedAmount(t);
              const credit = t.postings.find((p) => p.side === "credit");
              const debit = t.postings.find((p) => p.side === "debit");
              const subtitle =
                t.type === "transfer"
                  ? `${credit?.account_name} → ${debit?.account_name}`
                  : t.type === "expense"
                  ? `${debit?.account_name} · ${credit?.account_name}`
                  : `${debit?.account_name}`;
              return (
                <li
                  key={t.id}
                  onClick={() => navigate(`/transactions/${t.id}`)}
                  className="flex cursor-pointer items-center justify-between gap-3 py-3 active:bg-tg-secondaryBg"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">
                      {t.description || (t.type === "transfer" ? "Перевод" : t.type)}
                    </p>
                    <p className="truncate text-xs text-tg-hint">{subtitle}</p>
                  </div>
                  <div className="text-right">
                    <p className={`text-sm font-semibold tabular-nums ${cls}`}>
                      {sign}
                      {formatMoney(t.amount)}
                    </p>
                    <p className="text-[11px] text-tg-hint">{fmtTime(t.occurred_at)}</p>
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      ))}

      {query.hasNextPage && (
        <button
          onClick={() => query.fetchNextPage()}
          disabled={query.isFetchingNextPage}
          className="mx-auto mt-4 mb-4 rounded-full bg-tg-secondaryBg px-6 py-2 text-sm text-tg-text disabled:opacity-50"
        >
          {query.isFetchingNextPage ? "…" : "Показать ещё"}
        </button>
      )}

      <Fab onClick={() => navigate("/add")} />
    </div>
  );
}
