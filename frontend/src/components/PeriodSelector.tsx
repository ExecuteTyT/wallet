import { useMemo } from "react";
import type { PeriodKey } from "@/lib/periods";

const KEYS: { key: PeriodKey; label: string }[] = [
  { key: "week", label: "Неделя" },
  { key: "month", label: "Месяц" },
  { key: "year", label: "Год" },
  { key: "all", label: "Всё" },
];

export function PeriodSelector({
  value,
  onChange,
}: {
  value: PeriodKey;
  onChange: (key: PeriodKey) => void;
}) {
  const items = useMemo(() => KEYS, []);
  return (
    <div className="flex gap-1 rounded-xl bg-tg-secondaryBg p-1 text-xs">
      {items.map((it) => (
        <button
          key={it.key}
          onClick={() => onChange(it.key)}
          className={`flex-1 rounded-lg py-1.5 ${
            value === it.key ? "bg-tg-bg font-semibold" : "text-tg-hint"
          }`}
        >
          {it.label}
        </button>
      ))}
    </div>
  );
}
