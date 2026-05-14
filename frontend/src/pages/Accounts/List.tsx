import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { AccountCard } from "@/components/AccountCard";
import { Fab } from "@/components/Fab";
import { fetchAccounts, queryKeys } from "@/lib/queries";

export function AccountsList() {
  const navigate = useNavigate();
  const [showArchived, setShowArchived] = useState(false);

  const { data: active = [], isLoading } = useQuery({
    queryKey: queryKeys.accounts(),
    queryFn: () => fetchAccounts(),
  });
  const { data: all = [] } = useQuery({
    queryKey: [...queryKeys.accounts(), "archived"],
    queryFn: () => fetchAccounts(true),
    enabled: showArchived,
  });

  const archived = all.filter((a) => a.is_archived);

  return (
    <div className="flex min-h-full flex-col pb-20">
      <header className="px-4 pt-4">
        <h1 className="text-lg font-semibold">Счета</h1>
      </header>

      {isLoading && <p className="px-4 py-6 text-center text-tg-hint">Загрузка…</p>}

      <ul className="mt-4 space-y-2 px-4">
        {active.map((a) => (
          <li key={a.id}>
            <AccountCard account={a} onClick={() => navigate(`/accounts/${a.id}`)} />
          </li>
        ))}
      </ul>

      {!isLoading && active.length === 0 && (
        <p className="mx-4 mt-6 rounded-xl bg-tg-secondaryBg p-6 text-center text-tg-hint">
          Нет активных счетов. Добавьте первый кнопкой «+».
        </p>
      )}

      <div className="mt-4 px-4">
        <button
          onClick={() => setShowArchived((v) => !v)}
          className="text-sm text-tg-link"
        >
          {showArchived ? "Скрыть архив" : "Показать архив"}
        </button>
        {showArchived && (
          <ul className="mt-2 space-y-2">
            {archived.length === 0 && (
              <li className="text-sm text-tg-hint">Архив пуст</li>
            )}
            {archived.map((a) => (
              <li key={a.id}>
                <AccountCard account={a} onClick={() => navigate(`/accounts/${a.id}`)} />
              </li>
            ))}
          </ul>
        )}
      </div>

      <Fab onClick={() => navigate("/accounts/new")} />
    </div>
  );
}
