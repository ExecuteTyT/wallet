import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router-dom";
import { deleteTransaction, fetchTransaction, queryKeys } from "@/lib/queries";
import { formatMoney } from "@/lib/format";
import { useBackButton } from "@/hooks/useBackButton";
import { getWebApp, haptic } from "@/lib/telegram";
import dayjs from "dayjs";

export function TransactionDetail() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const qc = useQueryClient();

  useBackButton(() => navigate(-1));

  const { data: tx, isLoading, error } = useQuery({
    queryKey: queryKeys.transaction(id),
    queryFn: () => fetchTransaction(id),
    enabled: Boolean(id),
  });

  const del = useMutation({
    mutationFn: () => deleteTransaction(id),
    onSuccess: async () => {
      haptic("medium");
      await qc.invalidateQueries({ queryKey: ["transactions"] });
      await qc.invalidateQueries({ queryKey: ["accounts"] });
      navigate(-1);
    },
  });

  const onDelete = () => {
    const wa = getWebApp();
    if (wa) {
      wa.showPopup(
        {
          title: "Удалить?",
          message: "Операция и её проводки будут удалены безвозвратно.",
          buttons: [
            { id: "ok", type: "destructive", text: "Удалить" },
            { id: "cancel", type: "cancel" },
          ],
        },
        (btnId) => {
          if (btnId === "ok") del.mutate();
        },
      );
    } else if (confirm("Удалить операцию?")) {
      del.mutate();
    }
  };

  if (isLoading) return <div className="p-6 text-tg-hint">Загрузка…</div>;
  if (error || !tx)
    return <div className="p-6 text-center text-red-500">Не удалось загрузить</div>;

  return (
    <div className="flex min-h-full flex-col pb-20">
      <header className="px-4 pt-4">
        <p className="text-sm text-tg-hint">
          {tx.type === "expense"
            ? "Расход"
            : tx.type === "income"
            ? "Доход"
            : tx.type === "transfer"
            ? "Перевод"
            : tx.type}
        </p>
        <p
          className={`mt-1 text-3xl font-semibold tabular-nums ${
            tx.type === "expense"
              ? "text-red-500"
              : tx.type === "income"
              ? "text-green-500"
              : ""
          }`}
        >
          {tx.type === "expense" ? "−" : tx.type === "income" ? "+" : ""}
          {formatMoney(tx.amount)}
        </p>
        <p className="mt-1 text-xs text-tg-hint">
          {dayjs(tx.occurred_at).format("D MMMM YYYY, HH:mm")}
        </p>
      </header>

      {tx.description && (
        <section className="mt-4 rounded-xl bg-tg-secondaryBg mx-4 p-4">
          <p className="text-sm">{tx.description}</p>
        </section>
      )}

      <section className="mx-4 mt-4 rounded-xl bg-tg-secondaryBg p-4">
        <p className="mb-2 text-xs uppercase tracking-wide text-tg-hint">Проводки</p>
        <ul className="space-y-2">
          {tx.postings.map((p, i) => (
            <li key={i} className="flex items-center justify-between text-sm">
              <span>
                <span className="text-tg-hint">{p.side === "debit" ? "Dr" : "Cr"} </span>
                {p.account_name}
              </span>
              <span className="tabular-nums">{formatMoney(p.amount)}</span>
            </li>
          ))}
        </ul>
      </section>

      <div className="mt-6 flex gap-3 px-4">
        <button
          onClick={() => navigate(`/add?edit=${tx.id}`)}
          className="flex-1 rounded-xl bg-tg-secondaryBg py-3 text-sm font-medium"
        >
          Редактировать
        </button>
        <button
          onClick={onDelete}
          disabled={del.isPending}
          className="flex-1 rounded-xl bg-red-500/10 py-3 text-sm font-medium text-red-500 disabled:opacity-50"
        >
          Удалить
        </button>
      </div>
    </div>
  );
}
