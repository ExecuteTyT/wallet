import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { createAccount, queryKeys } from "@/lib/queries";
import { useBackButton } from "@/hooks/useBackButton";
import { useMainButton } from "@/hooks/useMainButton";
import { haptic } from "@/lib/telegram";

const subtypes = [
  { value: "card", label: "Карта" },
  { value: "bank", label: "Банк" },
  { value: "cash", label: "Наличные" },
];

export function NewAccount() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  useBackButton(() => navigate(-1));

  const [name, setName] = useState("");
  const [subtype, setSubtype] = useState<string>("card");
  const [opening, setOpening] = useState("");

  const mutate = useMutation({
    mutationFn: () =>
      createAccount({
        name: name.trim(),
        type: "asset",
        subtype,
        opening_balance: opening.trim() ? opening.replace(",", ".") : "0",
      }),
    onSuccess: async () => {
      haptic("medium");
      await qc.invalidateQueries({ queryKey: queryKeys.accounts() });
      navigate("/accounts", { replace: true });
    },
  });

  const valid = useMemo(() => {
    if (!name.trim()) return false;
    if (opening.trim()) {
      const n = Number(opening.replace(",", "."));
      return Number.isFinite(n) && n >= 0;
    }
    return true;
  }, [name, opening]);

  useMainButton({
    text: "Создать",
    enabled: valid && !mutate.isPending,
    onClick: () => mutate.mutate(),
  });

  return (
    <div className="flex min-h-full flex-col pb-24 px-4 pt-4">
      <h1 className="text-lg font-semibold">Новый счёт</h1>

      <section className="mt-4 rounded-xl bg-tg-secondaryBg p-4 space-y-4">
        <div>
          <label className="text-xs text-tg-hint">Название</label>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Например, Тинькофф"
            className="mt-1 w-full bg-transparent text-base outline-none"
            autoFocus
          />
        </div>
        <div>
          <label className="text-xs text-tg-hint">Тип</label>
          <div className="mt-2 flex gap-2">
            {subtypes.map((s) => (
              <button
                key={s.value}
                onClick={() => setSubtype(s.value)}
                className={`flex-1 rounded-lg py-2 text-sm ${
                  subtype === s.value
                    ? "bg-tg-button text-tg-buttonText"
                    : "bg-tg-bg text-tg-text"
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>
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
            placeholder="0"
            className="mt-1 w-full bg-transparent text-xl font-semibold tabular-nums outline-none"
          />
        </div>
      </section>

      {mutate.isError && (
        <p className="mx-1 mt-3 text-xs text-red-500">
          {(mutate.error as Error).message}
        </p>
      )}
    </div>
  );
}
