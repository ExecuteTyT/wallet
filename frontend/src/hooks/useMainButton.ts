import { useEffect } from "react";
import { getWebApp } from "@/lib/telegram";

interface MainButtonOpts {
  text: string;
  enabled?: boolean;
  visible?: boolean;
  onClick: () => void;
}

/** Show Telegram's MainButton while this hook is mounted, and clean up. */
export function useMainButton({ text, enabled = true, visible = true, onClick }: MainButtonOpts) {
  useEffect(() => {
    const wa = getWebApp();
    if (!wa) return;
    wa.MainButton.setText(text);
    if (enabled) wa.MainButton.enable();
    else wa.MainButton.disable();
    if (visible) wa.MainButton.show();
    else wa.MainButton.hide();
    wa.MainButton.onClick(onClick);
    return () => {
      wa.MainButton.offClick(onClick);
      wa.MainButton.hide();
    };
  }, [text, enabled, visible, onClick]);
}
