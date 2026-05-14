import type { Account } from "@/lib/types";
import { formatMoney } from "@/lib/format";

const subtypeIcon: Record<string, string> = {
  card: "💳",
  bank: "🏦",
  cash: "💵",
  goal: "🎯",
  debt_owed_to_me: "📈",
  debt_i_owe: "📉",
  category: "🏷️",
};

export function AccountCard({
  account,
  onClick,
}: {
  account: Account;
  onClick?: () => void;
}) {
  const icon = subtypeIcon[account.subtype ?? ""] ?? "💼";
  return (
    <button
      onClick={onClick}
      className="flex w-full items-center justify-between rounded-xl bg-tg-secondaryBg p-4 text-left active:bg-tg-secondaryBg/80"
    >
      <div className="flex items-center gap-3">
        <span className="text-2xl">{icon}</span>
        <div>
          <p className="text-sm font-medium">{account.name}</p>
          <p className="text-xs text-tg-hint">
            {account.is_archived ? "В архиве · " : ""}
            Начальный {formatMoney(account.opening_balance, account.currency)}
          </p>
        </div>
      </div>
      <p className="text-base font-semibold tabular-nums">
        {formatMoney(account.current_balance, account.currency)}
      </p>
    </button>
  );
}
