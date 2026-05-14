import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  CreateTransferBody,
  CreateTxBody,
  UpdateTxBody,
  createTransaction,
  createTransfer,
  fetchAccounts,
  fetchCategories,
  fetchProjects,
  fetchTransaction,
  queryKeys,
  updateTransaction,
} from "@/lib/queries";
import { formatMoney, todayIso } from "@/lib/format";
import { useBackButton } from "@/hooks/useBackButton";
import { useMainButton } from "@/hooks/useMainButton";
import { haptic } from "@/lib/telegram";
import type { Account, Category, UUID } from "@/lib/types";

type TxKind = "expense" | "income" | "transfer";

export function AddTransaction() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [params] = useSearchParams();
  const editId = params.get("edit");

  useBackButton(() => navigate(-1));

  const { data: accounts = [] } = useQuery({
    queryKey: queryKeys.accounts(),
    queryFn: () => fetchAccounts(),
  });
  const { data: incomeCats = [] } = useQuery({
    queryKey: queryKeys.categories("income"),
    queryFn: () => fetchCategories("income"),
  });
  const { data: expenseCats = [] } = useQuery({
    queryKey: queryKeys.categories("expense"),
    queryFn: () => fetchCategories("expense"),
  });
  const { data: projects = [] } = useQuery({
    queryKey: queryKeys.projects(),
    queryFn: fetchProjects,
  });

  const { data: existing } = useQuery({
    queryKey: queryKeys.transaction(editId ?? ""),
    queryFn: () => fetchTransaction(editId!),
    enabled: Boolean(editId),
  });

  // Form state
  const [kind, setKind] = useState<TxKind>("expense");
  const [amount, setAmount] = useState<string>("");
  const [accountId, setAccountId] = useState<UUID | "">("");
  const [toAccountId, setToAccountId] = useState<UUID | "">("");
  const [categoryId, setCategoryId] = useState<UUID | "">("");
  const [projectId, setProjectId] = useState<UUID | "">("");
  const [description, setDescription] = useState<string>("");

  const assetAccounts = useMemo(
    () => accounts.filter((a: Account) => a.type === "asset" && !a.is_archived),
    [accounts],
  );
  const visibleCats: Category[] = kind === "income" ? incomeCats : expenseCats;

  // Defaults
  useEffect(() => {
    if (!accountId && assetAccounts.length) setAccountId(assetAccounts[0].id);
    if (!toAccountId && assetAccounts.length > 1) setToAccountId(assetAccounts[1].id);
  }, [accountId, toAccountId, assetAccounts]);

  // Load existing for edit
  useEffect(() => {
    if (!existing) return;
    if (existing.type === "expense" || existing.type === "income") {
      setKind(existing.type);
      setAmount(existing.amount);
      const credit = existing.postings.find((p) => p.side === "credit");
      const debit = existing.postings.find((p) => p.side === "debit");
      if (existing.type === "expense" && credit) setAccountId(credit.account_id);
      if (existing.type === "income" && debit) setAccountId(debit.account_id);
    } else if (existing.type === "transfer") {
      setKind("transfer");
      setAmount(existing.amount);
      const credit = existing.postings.find((p) => p.side === "credit");
      const debit = existing.postings.find((p) => p.side === "debit");
      if (credit) setAccountId(credit.account_id);
      if (debit) setToAccountId(debit.account_id);
    }
    setDescription(existing.description ?? "");
    if (existing.project_id) setProjectId(existing.project_id);
  }, [existing]);

  const isValid = useMemo(() => {
    const n = Number(amount);
    if (!n || n <= 0) return false;
    if (!accountId) return false;
    if (kind === "transfer") return Boolean(toAccountId) && toAccountId !== accountId;
    return Boolean(categoryId) || Boolean(existing); // edit may keep existing category
  }, [amount, accountId, toAccountId, categoryId, kind, existing]);

  const mutate = useMutation({
    mutationFn: async () => {
      const occurred_at = existing?.occurred_at ?? todayIso();
      if (editId) {
        const body: UpdateTxBody = {
          amount,
          description: description || null,
          project_id: projectId || null,
        };
        if (kind === "transfer") {
          body.from_account_id = accountId as UUID;
          body.to_account_id = toAccountId as UUID;
        } else {
          body.account_id = accountId as UUID;
          if (categoryId) body.category_id = categoryId as UUID;
        }
        return updateTransaction(editId, body);
      }
      if (kind === "transfer") {
        const body: CreateTransferBody = {
          amount,
          occurred_at,
          from_account_id: accountId as UUID,
          to_account_id: toAccountId as UUID,
          description: description || null,
        };
        return createTransfer(body);
      }
      const body: CreateTxBody = {
        type: kind,
        amount,
        occurred_at,
        account_id: accountId as UUID,
        category_id: categoryId as UUID,
        description: description || null,
        project_id: kind === "income" && projectId ? (projectId as UUID) : null,
      };
      return createTransaction(body);
    },
    onSuccess: async () => {
      haptic("medium");
      await qc.invalidateQueries({ queryKey: ["transactions"] });
      await qc.invalidateQueries({ queryKey: ["accounts"] });
      navigate("/transactions");
    },
  });

  useMainButton({
    text: editId ? "Сохранить" : "Добавить",
    enabled: isValid && !mutate.isPending,
    onClick: () => mutate.mutate(),
  });

  return (
    <div className="flex min-h-full flex-col pb-24">
      <header className="px-4 pt-4">
        <h1 className="text-lg font-semibold">
          {editId ? "Редактировать" : "Новая операция"}
        </h1>
      </header>

      {!editId && (
        <div className="mx-4 mt-3 flex rounded-xl bg-tg-secondaryBg p-1 text-sm">
          {(["expense", "income", "transfer"] as TxKind[]).map((k) => (
            <button
              key={k}
              onClick={() => setKind(k)}
              className={`flex-1 rounded-lg py-2 ${
                kind === k ? "bg-tg-bg font-semibold" : "text-tg-hint"
              }`}
            >
              {k === "expense" ? "Расход" : k === "income" ? "Доход" : "Перевод"}
            </button>
          ))}
        </div>
      )}

      <section className="mx-4 mt-4 rounded-xl bg-tg-secondaryBg p-4">
        <p className="text-xs text-tg-hint">Сумма</p>
        <input
          type="number"
          inputMode="decimal"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          placeholder="0"
          step="0.01"
          min="0"
          className="mt-1 w-full bg-transparent text-3xl font-semibold tabular-nums outline-none"
          autoFocus
        />
        {amount && Number(amount) > 0 && (
          <p className="mt-1 text-xs text-tg-hint">{formatMoney(amount)}</p>
        )}
      </section>

      <section className="mx-4 mt-3 rounded-xl bg-tg-secondaryBg">
        <Field label={kind === "transfer" ? "Со счёта" : kind === "income" ? "Куда" : "Счёт"}>
          <select
            value={accountId}
            onChange={(e) => setAccountId(e.target.value)}
            className="bg-transparent text-right outline-none"
          >
            {assetAccounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </Field>

        {kind === "transfer" && (
          <Field label="На счёт">
            <select
              value={toAccountId}
              onChange={(e) => setToAccountId(e.target.value)}
              className="bg-transparent text-right outline-none"
            >
              {assetAccounts
                .filter((a) => a.id !== accountId)
                .map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
            </select>
          </Field>
        )}

        {kind !== "transfer" && (
          <Field label="Категория">
            <select
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
              className="bg-transparent text-right outline-none"
            >
              <option value="">— выбрать —</option>
              {visibleCats
                .filter((c) => !c.is_archived)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
            </select>
          </Field>
        )}

        {kind === "income" && projects.length > 0 && (
          <Field label="Проект">
            <select
              value={projectId}
              onChange={(e) => setProjectId(e.target.value)}
              className="bg-transparent text-right outline-none"
            >
              <option value="">— нет —</option>
              {projects
                .filter((p) => p.is_active)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
            </select>
          </Field>
        )}

        <Field label="Описание" last>
          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="например, Магнит"
            className="w-1/2 bg-transparent text-right outline-none"
          />
        </Field>
      </section>

      {kind === "transfer" && accountId && toAccountId && accountId === toAccountId && (
        <p className="mx-4 mt-2 text-xs text-red-500">Выберите разные счета</p>
      )}

      {mutate.isError && (
        <p className="mx-4 mt-2 text-xs text-red-500">
          {(mutate.error as Error).message}
        </p>
      )}
    </div>
  );
}

function Field({
  label,
  children,
  last = false,
}: {
  label: string;
  children: React.ReactNode;
  last?: boolean;
}) {
  return (
    <div
      className={`flex items-center justify-between px-4 py-3 ${
        last ? "" : "border-b border-tg-hint/10"
      }`}
    >
      <span className="text-sm text-tg-hint">{label}</span>
      <span className="ml-3 flex-1 text-right text-sm">{children}</span>
    </div>
  );
}
