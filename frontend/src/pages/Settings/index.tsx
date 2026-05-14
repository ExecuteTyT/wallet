import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { exportAllUrl, fetchIntegrations, fetchMe, queryKeys } from "@/lib/queries";
import { getRawInitData } from "@/lib/telegram";

export function Settings() {
  const navigate = useNavigate();
  const me = useQuery({ queryKey: queryKeys.authMe, queryFn: fetchMe });
  const integrations = useQuery({
    queryKey: queryKeys.integrations(),
    queryFn: fetchIntegrations,
  });

  const yookassa = integrations.data?.find((i) => i.kind === "yookassa" && i.is_active);

  return (
    <div className="flex min-h-full flex-col pb-20">
      <header className="px-4 pt-4">
        <h1 className="text-lg font-semibold">Настройки</h1>
      </header>

      <Section title="Профиль">
        <Row label="Имя" value={me.data?.user.first_name ?? "—"} />
        <Row label="Telegram ID" value={String(me.data?.user.tg_id ?? "")} mono />
        <Row label="Язык" value={me.data?.user.language_code ?? "—"} />
      </Section>

      <Section title="Интеграции">
        <button
          onClick={() => navigate("/settings/integrations/yookassa")}
          className="flex w-full items-center justify-between px-4 py-3"
        >
          <span className="text-sm">ЮKassa</span>
          <span className="text-xs text-tg-hint">
            {yookassa
              ? yookassa.shop_id_masked
                ? `${yookassa.shop_id_masked} →`
                : "Подключено →"
              : "Не подключено →"}
          </span>
        </button>
      </Section>

      <Section title="Данные">
        <button
          onClick={() => navigate("/settings/import")}
          className="flex w-full items-center justify-between px-4 py-3 text-sm"
        >
          <span>Импорт выписки</span>
          <span className="text-xs text-tg-hint">CSV / PDF →</span>
        </button>
        <button
          onClick={() => downloadExport()}
          className="flex w-full items-center justify-between px-4 py-3 text-sm"
        >
          <span>Скачать всё (.zip)</span>
          <span className="text-xs text-tg-hint">→</span>
        </button>
      </Section>

      <Section title="О приложении">
        <Row label="Версия" value="0.5.0" mono />
      </Section>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-4">
      <h2 className="px-4 pb-1 text-xs uppercase tracking-wide text-tg-hint">{title}</h2>
      <div className="mx-4 divide-y divide-tg-hint/10 rounded-xl bg-tg-secondaryBg">
        {children}
      </div>
    </section>
  );
}

async function downloadExport() {
  // The export endpoint is auth-gated; we need to send the initData header,
  // so we fetch the blob ourselves and trigger a synthetic anchor click.
  const raw = getRawInitData();
  const res = await fetch(exportAllUrl(), {
    headers: raw ? { Authorization: `tma ${raw}` } : {},
  });
  if (!res.ok) {
    alert("Не удалось скачать экспорт");
    return;
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `hisab-export-${new Date().toISOString().slice(0, 10)}.zip`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function Row({
  label,
  value,
  mono = false,
  disabled = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
  disabled?: boolean;
}) {
  return (
    <div
      className={`flex items-center justify-between px-4 py-3 text-sm ${
        disabled ? "opacity-50" : ""
      }`}
    >
      <span className="text-tg-hint">{label}</span>
      <span className={mono ? "font-mono" : ""}>{value}</span>
    </div>
  );
}
