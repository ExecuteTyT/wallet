import type { MouseEventHandler } from "react";
import { haptic } from "@/lib/telegram";

export function Fab({ onClick, label = "+" }: { onClick: MouseEventHandler; label?: string }) {
  return (
    <button
      type="button"
      onClick={(e) => {
        haptic("light");
        onClick(e);
      }}
      className="fixed bottom-20 right-4 z-20 flex h-14 w-14 items-center justify-center rounded-full bg-tg-button text-2xl font-semibold text-tg-buttonText shadow-lg active:scale-95"
      aria-label="Добавить операцию"
    >
      {label}
    </button>
  );
}
