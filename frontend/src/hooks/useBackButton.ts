import { useEffect } from "react";
import { getWebApp } from "@/lib/telegram";

export function useBackButton(onBack: () => void, visible = true) {
  useEffect(() => {
    const wa = getWebApp();
    if (!wa) return;
    if (visible) wa.BackButton.show();
    else wa.BackButton.hide();
    wa.BackButton.onClick(onBack);
    return () => {
      wa.BackButton.offClick(onBack);
      wa.BackButton.hide();
    };
  }, [onBack, visible]);
}
