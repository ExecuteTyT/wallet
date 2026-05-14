import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router-dom";
import {
  archiveAccount,
  fetchAccount,
  fetchTransactions,
  queryKeys,
  updateAccount,
} from "@/lib/queries";
import { dayLabel, dayKey, formatMoney, fmtTime } from "@/lib/format";
import { useBackButton } from "@/hooks/useBackButton";
import { getWebApp, haptic } from "@/lib/telegram";
import type { Transaction, UUID } from "@/lib/types";

function signed(t: Transaction): { sign: "+" | "−" | ""; cls: string } {
  if (t.type === "expense") return { sign: "−", cls: "text-red-500" };
  if (t.type === "income") return { sign: "+", cls: "text-green-500" };
  return { sign: "", cls: "text-tg-hint" };
}

export function AccountDetail() {
  const { id = "" } = useParams<{ id: UUID }>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  useBackButton(() => navigate(-1));

  const { data: account, isLoading } = useQuery({
    queryKey: queryKeys.account(id),
    queryFn: () => fetchAccount(id),
    enabled: Boolean(id),
  });

  const { data: txs } = useQuery({
    queryKey: queryKeys.transactions({ account_id: id, limit: 20 }),
    queryFn: () => fetchTransactions({ account_id: id, limit: 20 }),
    enabled: Boolean(id),
  });

  const [editOpen, setEditOpen] = useState(false);
  const [name, setName] = useState("");
  const [opening, setOpening] = useState("");

  const startEdit = () => {
    if (!account) return;
    setName(account.name);
    setOpening(account.opening_balance);
    setEditOpen(true);
  };

  const saveEdit = useMutation({
    mutationFn: () =>
      updateAccount(id, {
        name: name.trim() || undefined,
        opening_balance: opening.trim() ? opening.trim() : undefined,
      }),
    onSuccess: async () => {
      haptic("medium");
      await qc.invalidateQueries({ queryKey: queryKeys.account(id) });
      await qc.invalidateQueries({ queryKey: queryKeys.accounts() });
      setEditOpen(false);
    },
  });

  const archive = useMutation({
    mutationFn: () => archiveAccount(id),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: queryKeys.accounts() });
      navigate(-1);
    },
  });

  const confirmArchive = () => {
    const wa = getWebApp();
    if (wa) {
      wa.showPopup(
        {
          title: "В архив?",
          message: "Счёт скроется из списка. Операции по нему сохраняются.",
          buttons: [
            { id: "ok", type: "destructive", text: "В архив" },
            { id: "cancel", type: "cancel" },
          ],
        },
        (btnId) => {
          if (btnId === "ok") archive.mutate();
        },
      );
    } else if (confirm("Архивировать счёт?")) {
      archive.mutate();
    }
  };

  if (isLoading) return <p className="p-6 text-tg-hint">Загрузка…</p>;
  if (!account)
    return <p className="p-6 text-center text-red-500">Счёт не найден</p>;

  const items = txs?.items ?? [];
  const groups: Record<string, Transaction[]> = {};
  for (const t of items) {
    const k = dayKey(t.occurred_at);
    (groups[k] ??= []).push(t);
  }

  return (
    <div className="flex min-h-full flex-col pb-20">
      <header className="px-4 pt-4">
        <p className="text-sm text-tg-hint">{account.name}</p>
        <p className="mt-1 text-3xl font-semibold tabular-nums">
          {formatMoney(account.current_balance, account.currency)}
        </p>
        <p className="mt-1 text-xs text-tg-hint">
          Начальный остаток: {formatMoney(account.opening_balance, account.currency)}
        </p>
      </header>

      <div className="mx-4 mt-4 flex gap-2">
        {account.type === "asset" && !account.is_archived && (
          <button
            onClick={() => navigate(`/accounts/${account.id}/reconcile`)}
            className="flex-1 rounded-xl bg-tg-button py-3 text-sm font-semibold text-tg-buttonText"
          >
            Сверить
          </button>
        )}
        <button
          onClick={startEdit}
          className="flex-1 rounded-xl bg-tg-secondaryBg py-3 text-sm font-medium"
        >
          Редактировать
        </button>
        {!account.is_archived && (
          <button
            onClick={confirmArchive}
            disabled={archive.isPending}
            className="flex-1 rounded-xl bg-red-500/10 py-3 text-sm font-medium text-red-500 disabled:opacity-50"
          >
            В архив
          </button>
        )}
      </div>

      {editOpen && (
        <section className="mx-4 mt-4 space-y-3 rounded-xl bg-tg-secondaryBg p-4">
          <div>
            <label className="text-xs text-tg-hint">Название</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 w-full bg-transparent text-base outline-none"
            />
          </div>
          <div>
            <label className="text-xs text-tg-hint">Начальный баланс</label>
            <input
              type="number"
              inputMode="decimal"
              step="0.01"
              min="0"
              value={opening}
              onChange={(e) => setOpening(e.target.value)}
              className="mt-1 w-full bg-transparent text-base tabular-nums outline-none"
            />
          </div>
          <div className="flex gap-2 pt-2">
            <button
              onClick={() => setEditOpen(false)}
              className="flex-1 rounded-lg bg-tg-bg py-2 text-sm"
            >
              Отмена
            </button>
            <button
              onClick={() => saveEdit.mutate()}
              disabled={saveEdit.isPending}
              className="flex-1 rounded-lg bg-tg-button py-2 text-sm font-semibold text-tg-buttonText disabled:opacity-50"
            >
              Сохранить
            </button>
          </div>
        </section>
      )}

      <section className="mt-6 px-4">
        <h2 className="text-sm font-semibold">Операции по счёту</h2>
        {items.length === 0 && (
          <p className="mt-3 rounded-xl bg-tg-secondaryBg p-4 text-center text-sm text-tg-hint">
            Пока пусто.
          </p>
        )}
        {Object.keys(groups).map((dk) => (
          <div key={dk} className="mt-4">
            <p className="text-xs uppercase tracking-wide text-tg-hint">
              {dayLabel(groups[dk][0].occurred_at)}
            </p>
            <ul className="mt-1 divide-y divide-tg-hint/10">
              {groups[dk].map((t) => {
                const { sign, cls } = signed(t);
                return (
                  <li
                    key={t.id}
                    onClick={() => navigate(`/transactions/${t.id}`)}
                    className="flex cursor-pointer items-center justify-between py-3"
                  >
                    <div>
                      <p className="text-sm font-medium">
                        {t.description ||
                          (t.type === "transfer" ? "Перевод" : t.type)}
                      </p>
                      <p className="text-xs text-tg-hint">{fmtTime(t.occurred_at)}</p>
                    </div>
                    <span className={`text-sm font-semibold tabular-nums ${cls}`}>
                      {sign}
                      {formatMoney(t.amount)}
                    </span>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </section>
    </div>
  );
}
