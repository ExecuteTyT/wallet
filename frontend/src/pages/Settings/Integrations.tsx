import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import {
  fetchAccounts,
  fetchIntegrations,
  fetchProjects,
  queryKeys,
  upsertYookassaIntegration,
} from "@/lib/queries";
import { useBackButton } from "@/hooks/useBackButton";
import { useMainButton } from "@/hooks/useMainButton";
import { haptic } from "@/lib/telegram";
import type { UUID } from "@/lib/types";

export function YookassaIntegration() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  useBackButton(() => navigate(-1));

  const existing = useQuery({
    queryKey: queryKeys.integrations(),
    queryFn: fetchIntegrations,
  });
  const yk = existing.data?.find((i) => i.kind === "yookassa" && i.is_active);

  const accountsQ = useQuery({
    queryKey: queryKeys.accounts(),
    queryFn: () => fetchAccounts(),
  });
  const projectsQ = useQuery({
    queryKey: queryKeys.projects(),
    queryFn: fetchProjects,
  });

  const [shopId, setShopId] = useState("");
  const [secret, setSecret] = useState("");
  const [accountId, setAccountId] = useState<UUID | "">(
    yk?.target_account_id ?? "",
  );
  const [projectId, setProjectId] = useState<UUID | "">(yk?.project_id ?? "");

  const mutate = useMutation({
    mutationFn: () =>
      upsertYookassaIntegration({
        shop_id: shopId.trim(),
        secret_key: secret.trim(),
        target_account_id: accountId || null,
        project_id: projectId || null,
      }),
    onSuccess: async () => {
      haptic("medium");
      await qc.invalidateQueries({ queryKey: queryKeys.integrations() });
      setShopId("");
      setSecret("");
    },
  });

  const valid = useMemo(
    () => Boolean(shopId.trim() && secret.trim()),
    [shopId, secret],
  );

  useMainButton({
    text: yk ? "Обновить" : "Подключить",
    enabled: valid && !mutate.isPending,
    onClick: () => mutate.mutate(),
  });

  const assets = (accountsQ.data ?? []).filter(
    (a) => a.type === "asset" && !a.is_archived,
  );
  const projects = (projectsQ.data ?? []).filter((p) => p.is_active);

  return (
    <div className="flex min-h-full flex-col px-4 pt-4 pb-24">
      <h1 className="text-lg font-semibold">ЮKassa</h1>
      <p className="mt-2 text-sm text-tg-hint">
        Поступления с указанной кассы будут автоматически записываться как доход.
      </p>

      {yk && (
        <div className="mt-4 rounded-xl bg-tg-secondaryBg p-3 text-sm">
          <p>
            Сейчас подключено:{" "}
            <span className="font-medium">{yk.shop_id_masked ?? "shop ****"}</span>
          </p>
          {yk.last_sync_at && (
            <p className="text-xs text-tg-hint">
              Последняя синхронизация: {new Date(yk.last_sync_at).toLocaleString("ru-RU")}
            </p>
          )}
          <p className="mt-1 text-xs text-tg-hint">
            Введите новые ключи, чтобы перезаписать.
          </p>
        </div>
      )}

      <section className="mt-4 space-y-3 rounded-xl bg-tg-secondaryBg p-4">
        <div>
          <label className="text-xs text-tg-hint">Shop ID</label>
          <input
            value={shopId}
            onChange={(e) => setShopId(e.target.value)}
            placeholder="1234567"
            inputMode="numeric"
            className="mt-1 w-full bg-transparent font-mono text-base outline-none"
            autoFocus
          />
        </div>
        <div>
          <label className="text-xs text-tg-hint">Secret Key</label>
          <input
            value={secret}
            onChange={(e) => setSecret(e.target.value)}
            placeholder="live_..."
            type="password"
            className="mt-1 w-full bg-transparent font-mono text-base outline-none"
          />
        </div>
        <div>
          <label className="text-xs text-tg-hint">Зачислять на счёт</label>
          <select
            value={accountId}
            onChange={(e) => setAccountId(e.target.value)}
            className="mt-1 w-full bg-transparent text-base outline-none"
          >
            <option value="">— по умолчанию —</option>
            {assets.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-xs text-tg-hint">Тег проекта</label>
          <select
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            className="mt-1 w-full bg-transparent text-base outline-none"
          >
            <option value="">— без проекта —</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
      </section>

      <p className="mt-3 text-xs text-tg-hint">
        Ключи шифруются AES-GCM на сервере. После сохранения мы регистрируем
        webhook на <span className="font-mono">payment.succeeded</span>.
      </p>

      {mutate.isSuccess && (
        <p className="mt-3 rounded-lg bg-green-500/10 p-3 text-sm text-green-600">
          Webhook активен ✓
        </p>
      )}
      {mutate.isError && (
        <p className="mt-3 text-xs text-red-500">
          {(mutate.error as Error).message}
        </p>
      )}
    </div>
  );
}
