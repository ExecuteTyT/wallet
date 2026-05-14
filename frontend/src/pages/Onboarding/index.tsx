import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  archiveCategory,
  fetchAccounts,
  fetchCategories,
  queryKeys,
  updateAccount,
  updateMe,
} from "@/lib/queries";
import { formatMoney } from "@/lib/format";
import { useMainButton } from "@/hooks/useMainButton";
import type { Category, UUID } from "@/lib/types";

interface Props {
  firstName: string;
  onDone: () => void;
}

type Step = 0 | 1 | 2 | 3;

export function Onboarding({ firstName, onDone }: Props) {
  const [step, setStep] = useState<Step>(0);
  const qc = useQueryClient();

  const { data: incomeCats = [] } = useQuery({
    queryKey: queryKeys.categories("income"),
    queryFn: () => fetchCategories("income"),
  });
  const { data: expenseCats = [] } = useQuery({
    queryKey: queryKeys.categories("expense"),
    queryFn: () => fetchCategories("expense"),
  });
  const { data: accounts = [] } = useQuery({
    queryKey: queryKeys.accounts(),
    queryFn: () => fetchAccounts(),
  });

  // Step 2: which categories the user keeps active.
  const [deselected, setDeselected] = useState<Set<UUID>>(new Set());
  // Step 3: opening balances per default account.
  const [balances, setBalances] = useState<Record<UUID, string>>({});

  const psb = accounts.find((a) => a.name === "ПСБ карта");
  const zanachka = accounts.find((a) => a.name === "Заначка");

  const persistStep2 = useMutation({
    mutationFn: async () => {
      await Promise.all(
        Array.from(deselected).map((id) => archiveCategory(id).catch(() => null)),
      );
    },
  });
  const persistStep3 = useMutation({
    mutationFn: async () => {
      const ops: Promise<unknown>[] = [];
      for (const [id, raw] of Object.entries(balances)) {
        const v = (raw || "0").replace(",", ".");
        const num = Number(v);
        if (!Number.isFinite(num) || num < 0) continue;
        ops.push(updateAccount(id, { opening_balance: num.toFixed(2) }));
      }
      await Promise.all(ops);
    },
  });
  const finish = useMutation({
    mutationFn: () => updateMe({ onboarded: true }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: queryKeys.authMe });
      await qc.invalidateQueries({ queryKey: queryKeys.accounts() });
      onDone();
    },
  });

  const advance = async () => {
    if (step === 1) await persistStep2.mutateAsync();
    if (step === 2) await persistStep3.mutateAsync();
    if (step === 3) {
      await finish.mutateAsync();
      return;
    }
    setStep((step + 1) as Step);
  };

  const step3Valid = useMemo(() => {
    if (!psb || !zanachka) return true; // accounts not loaded yet — allow advancing
    const v1 = (balances[psb.id] ?? "").trim();
    const v2 = (balances[zanachka.id] ?? "").trim();
    const ok = (v: string) => {
      if (v === "") return true; // empty = keep 0
      const n = Number(v.replace(",", "."));
      return Number.isFinite(n) && n >= 0;
    };
    return ok(v1) && ok(v2);
  }, [balances, psb, zanachka]);

  const mainText =
    step === 0 ? "Начать" : step === 3 ? "Открыть Hisab" : "Дальше";
  const mainEnabled =
    step === 2 ? step3Valid && !persistStep3.isPending : !finish.isPending;
  useMainButton({ text: mainText, enabled: mainEnabled, onClick: advance });

  return (
    <div className="flex min-h-screen flex-col px-6 py-8">
      <Progress step={step} />
      <div className="mt-8 flex-1">
        {step === 0 && <StepWelcome firstName={firstName} />}
        {step === 1 && (
          <StepCategories
            income={incomeCats}
            expense={expenseCats}
            deselected={deselected}
            toggle={(id) =>
              setDeselected((prev) => {
                const next = new Set(prev);
                if (next.has(id)) next.delete(id);
                else next.add(id);
                return next;
              })
            }
          />
        )}
        {step === 2 && (
          <StepBalances
            psb={psb}
            zanachka={zanachka}
            balances={balances}
            setBalance={(id, v) => setBalances((b) => ({ ...b, [id]: v }))}
            error={!step3Valid ? "Введите неотрицательное число" : null}
          />
        )}
        {step === 3 && <StepDone />}
      </div>
    </div>
  );
}

function Progress({ step }: { step: number }) {
  return (
    <div className="flex gap-1.5">
      {[0, 1, 2, 3].map((i) => (
        <div
          key={i}
          className={`h-1 flex-1 rounded-full ${
            i <= step ? "bg-tg-button" : "bg-tg-hint/30"
          }`}
        />
      ))}
    </div>
  );
}

function StepWelcome({ firstName }: { firstName: string }) {
  return (
    <div className="flex h-full flex-col items-center justify-center text-center">
      <div className="text-6xl">💰</div>
      <h1 className="mt-6 text-2xl font-semibold">Привет, {firstName}!</h1>
      <p className="mt-3 text-tg-hint">
        Hisab — личный финансовый учёт в Telegram. Настроим за минуту.
      </p>
      <ul className="mt-6 space-y-2 text-sm text-tg-hint">
        <li>✓ Учёт расходов и доходов</li>
        <li>✓ Цели и аналитика</li>
        <li>✓ Все данные — у тебя</li>
      </ul>
    </div>
  );
}

function StepCategories({
  income,
  expense,
  deselected,
  toggle,
}: {
  income: Category[];
  expense: Category[];
  deselected: Set<UUID>;
  toggle: (id: UUID) => void;
}) {
  return (
    <div>
      <h2 className="text-xl font-semibold">Категории</h2>
      <p className="mt-2 text-sm text-tg-hint">
        Снимите галочки с тех, что не нужны. Их всегда можно добавить позже.
      </p>

      <h3 className="mt-6 text-xs font-semibold uppercase tracking-wide text-tg-hint">
        Расходы
      </h3>
      <ul className="mt-2 space-y-1">
        {expense.map((c) => (
          <CategoryRow key={c.id} c={c} active={!deselected.has(c.id)} onToggle={() => toggle(c.id)} />
        ))}
      </ul>

      <h3 className="mt-6 text-xs font-semibold uppercase tracking-wide text-tg-hint">
        Доходы
      </h3>
      <ul className="mt-2 space-y-1">
        {income.map((c) => (
          <CategoryRow key={c.id} c={c} active={!deselected.has(c.id)} onToggle={() => toggle(c.id)} />
        ))}
      </ul>
    </div>
  );
}

function CategoryRow({
  c,
  active,
  onToggle,
}: {
  c: Category;
  active: boolean;
  onToggle: () => void;
}) {
  return (
    <li>
      <label className="flex cursor-pointer items-center justify-between rounded-lg bg-tg-secondaryBg px-3 py-2.5">
        <span className={active ? "" : "text-tg-hint line-through"}>{c.name}</span>
        <input
          type="checkbox"
          checked={active}
          onChange={onToggle}
          className="h-5 w-5 accent-tg-button"
        />
      </label>
    </li>
  );
}

function StepBalances({
  psb,
  zanachka,
  balances,
  setBalance,
  error,
}: {
  psb: { id: UUID; name: string } | undefined;
  zanachka: { id: UUID; name: string } | undefined;
  balances: Record<UUID, string>;
  setBalance: (id: UUID, v: string) => void;
  error: string | null;
}) {
  return (
    <div>
      <h2 className="text-xl font-semibold">Начальные балансы</h2>
      <p className="mt-2 text-sm text-tg-hint">
        Введите остатки на счетах сейчас. Можно оставить нули и обновить позже.
      </p>

      <div className="mt-6 space-y-3">
        {psb && (
          <BalanceField
            label={psb.name}
            value={balances[psb.id] ?? ""}
            onChange={(v) => setBalance(psb.id, v)}
          />
        )}
        {zanachka && (
          <BalanceField
            label={zanachka.name}
            value={balances[zanachka.id] ?? ""}
            onChange={(v) => setBalance(zanachka.id, v)}
          />
        )}
      </div>
      {error && <p className="mt-3 text-xs text-red-500">{error}</p>}
    </div>
  );
}

function BalanceField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <label className="block rounded-xl bg-tg-secondaryBg px-4 py-3">
      <span className="text-xs text-tg-hint">{label}</span>
      <input
        type="number"
        inputMode="decimal"
        step="0.01"
        min="0"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="0"
        className="mt-1 w-full bg-transparent text-xl font-semibold tabular-nums outline-none"
      />
      {value && Number(value.replace(",", ".")) > 0 && (
        <span className="mt-1 block text-xs text-tg-hint">
          {formatMoney(value.replace(",", "."))}
        </span>
      )}
    </label>
  );
}

function StepDone() {
  return (
    <div className="flex h-full flex-col items-center justify-center text-center">
      <div className="text-6xl">🎉</div>
      <h1 className="mt-6 text-2xl font-semibold">Готово!</h1>
      <p className="mt-3 text-tg-hint">
        Откройте Hisab и добавьте первую операцию.
      </p>
    </div>
  );
}
