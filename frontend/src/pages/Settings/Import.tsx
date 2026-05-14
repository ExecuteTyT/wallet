import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import dayjs from "dayjs";
import {
  CommitImportRow,
  commitImport,
  fetchAccounts,
  fetchCategories,
  previewImport,
  queryKeys,
} from "@/lib/queries";
import { useBackButton } from "@/hooks/useBackButton";
import { haptic } from "@/lib/telegram";
import type {
  Account,
  Category,
  ImportPreviewResponse,
  UUID,
} from "@/lib/types";

type Mapping = { date: string; amount: string; description: string; counterparty: string };

interface DraftRow {
  date: string;
  amount: string;
  description: string;
  counterparty: string;
  kind: "expense" | "income" | "skip";
  category_id: UUID | "";
}

export function ImportStatement() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  useBackButton(() => navigate(-1));

  const accountsQ = useQuery({
    queryKey: queryKeys.accounts(),
    queryFn: () => fetchAccounts(),
  });
  const expenseQ = useQuery({
    queryKey: queryKeys.categories("expense"),
    queryFn: () => fetchCategories("expense"),
  });
  const incomeQ = useQuery({
    queryKey: queryKeys.categories("income"),
    queryFn: () => fetchCategories("income"),
  });

  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null);
  const [mapping, setMapping] = useState<Mapping>({
    date: "",
    amount: "",
    description: "",
    counterparty: "",
  });
  const [accountId, setAccountId] = useState<UUID | "">("");
  const [dedupe, setDedupe] = useState(true);
  const [draft, setDraft] = useState<DraftRow[]>([]);
  const [result, setResult] = useState<{
    imported: number;
    skipped: number;
    errors: string[];
  } | null>(null);

  const assets = (accountsQ.data ?? []).filter(
    (a: Account) => a.type === "asset" && !a.is_archived,
  );

  const prev = useMutation({
    mutationFn: previewImport,
    onSuccess: (data) => {
      setPreview(data);
      const m: Mapping = {
        date: data.suggested_mapping.date ?? "",
        amount: data.suggested_mapping.amount ?? "",
        description: data.suggested_mapping.description ?? "",
        counterparty: data.suggested_mapping.counterparty ?? "",
      };
      setMapping(m);
      setDraft(buildDraft(data, m));
      if (!accountId && assets[0]) setAccountId(assets[0].id);
    },
  });

  const commit = useMutation({
    mutationFn: () => {
      if (!preview || !accountId) throw new Error("preview/account missing");
      const rows: CommitImportRow[] = draft
        .filter((r) => r.kind === "skip" || (r.amount && r.date && r.category_id))
        .map((r) => ({
          date: r.date,
          amount: r.amount,
          description: r.description || null,
          counterparty: r.counterparty || null,
          kind: r.kind,
          category_id: r.kind === "skip" ? null : (r.category_id as UUID),
        }));
      return commitImport({
        filename: preview.filename,
        account_id: accountId as UUID,
        dedupe,
        rows,
      });
    },
    onSuccess: async (res) => {
      haptic("medium");
      setResult(res);
      await qc.invalidateQueries({ queryKey: ["transactions"] });
      await qc.invalidateQueries({ queryKey: queryKeys.accounts() });
    },
  });

  const onFile = (file: File | null) => {
    if (!file) return;
    setPreview(null);
    setDraft([]);
    setResult(null);
    prev.mutate(file);
  };

  const rebuild = (m: Mapping) => {
    setMapping(m);
    if (preview) setDraft(buildDraft(preview, m));
  };

  const canCommit = useMemo(
    () => Boolean(preview && accountId && draft.length > 0),
    [preview, accountId, draft.length],
  );

  return (
    <div className="flex min-h-full flex-col px-4 pt-4 pb-24">
      <h1 className="text-lg font-semibold">Импорт выписки</h1>

      {!preview && (
        <label
          htmlFor="upload"
          className="mt-4 flex h-32 cursor-pointer items-center justify-center rounded-xl border-2 border-dashed border-tg-hint/30 text-center text-tg-hint"
        >
          <div>
            <p>Перетащите CSV или PDF</p>
            <p className="text-xs">или нажмите, чтобы выбрать файл</p>
          </div>
          <input
            id="upload"
            type="file"
            accept=".csv,.pdf,text/csv,application/pdf"
            className="hidden"
            onChange={(e) => onFile(e.target.files?.[0] ?? null)}
          />
        </label>
      )}

      {prev.isPending && <p className="mt-4 text-sm text-tg-hint">Парсим…</p>}
      {prev.isError && (
        <p className="mt-3 text-xs text-red-500">
          {(prev.error as Error).message}
        </p>
      )}

      {preview && !result && (
        <>
          <section className="mt-4 rounded-xl bg-tg-secondaryBg p-4 space-y-3">
            <Field label="Счёт">
              <select
                value={accountId}
                onChange={(e) => setAccountId(e.target.value)}
                className="bg-transparent text-right outline-none"
              >
                {assets.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Колонка с датой">
              <ColPicker
                value={mapping.date}
                headers={preview.headers}
                onChange={(v) => rebuild({ ...mapping, date: v })}
              />
            </Field>
            <Field label="Колонка с суммой">
              <ColPicker
                value={mapping.amount}
                headers={preview.headers}
                onChange={(v) => rebuild({ ...mapping, amount: v })}
              />
            </Field>
            <Field label="Колонка с описанием">
              <ColPicker
                value={mapping.description}
                headers={preview.headers}
                onChange={(v) => rebuild({ ...mapping, description: v })}
              />
            </Field>
            <label className="flex items-center gap-2 pt-2 text-sm">
              <input
                type="checkbox"
                checked={dedupe}
                onChange={(e) => setDedupe(e.target.checked)}
                className="h-4 w-4 accent-tg-button"
              />
              Не загружать дубликаты
            </label>
          </section>

          <section className="mt-4">
            <h2 className="text-sm font-semibold">
              Превью ({draft.length} строк)
            </h2>
            <ul className="mt-2 space-y-2">
              {draft.slice(0, 50).map((r, i) => (
                <DraftRowEditor
                  key={i}
                  row={r}
                  onChange={(next) =>
                    setDraft((prev) => prev.map((x, j) => (j === i ? next : x)))
                  }
                  income={incomeQ.data ?? []}
                  expense={expenseQ.data ?? []}
                />
              ))}
              {draft.length > 50 && (
                <li className="text-xs text-tg-hint">
                  …и ещё {draft.length - 50} строк (импортируются молча)
                </li>
              )}
            </ul>
          </section>

          <button
            onClick={() => commit.mutate()}
            disabled={!canCommit || commit.isPending}
            className="mt-6 rounded-xl bg-tg-button py-3 text-base font-semibold text-tg-buttonText disabled:opacity-50"
          >
            {commit.isPending ? "Импортируем…" : `Импортировать ${draft.length}`}
          </button>
          {commit.isError && (
            <p className="mt-2 text-xs text-red-500">
              {(commit.error as Error).message}
            </p>
          )}
        </>
      )}

      {result && (
        <section className="mt-4 rounded-xl bg-green-500/10 p-4 text-sm">
          <p>
            Импортировано: <b>{result.imported}</b>, пропущено{" "}
            <b>{result.skipped}</b>
          </p>
          {result.errors.length > 0 && (
            <ul className="mt-2 list-inside list-disc text-xs text-red-500">
              {result.errors.slice(0, 5).map((e, i) => (
                <li key={i}>{e}</li>
              ))}
            </ul>
          )}
          <button
            onClick={() => navigate("/transactions")}
            className="mt-3 text-tg-link"
          >
            Открыть операции →
          </button>
        </section>
      )}
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between text-sm">
      <span className="text-tg-hint">{label}</span>
      <span className="ml-3 flex-1 text-right">{children}</span>
    </div>
  );
}

function ColPicker({
  value,
  headers,
  onChange,
}: {
  value: string;
  headers: string[];
  onChange: (v: string) => void;
}) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="bg-transparent text-right outline-none"
    >
      <option value="">—</option>
      {headers.map((h) => (
        <option key={h} value={h}>
          {h}
        </option>
      ))}
    </select>
  );
}

function DraftRowEditor({
  row,
  onChange,
  income,
  expense,
}: {
  row: DraftRow;
  onChange: (next: DraftRow) => void;
  income: Category[];
  expense: Category[];
}) {
  const cats = row.kind === "income" ? income : expense;
  return (
    <li className="rounded-lg bg-tg-secondaryBg p-3 text-xs">
      <div className="flex items-center justify-between gap-2">
        <span className="text-tg-hint">
          {row.date ? dayjs(row.date).format("D MMM") : "?"}
        </span>
        <span className="font-medium tabular-nums">{row.amount || "?"}</span>
      </div>
      <p className="mt-1 truncate text-tg-text">{row.description || row.counterparty || "—"}</p>
      <div className="mt-2 flex gap-1">
        {(["expense", "income", "skip"] as const).map((k) => (
          <button
            key={k}
            onClick={() => onChange({ ...row, kind: k })}
            className={`flex-1 rounded py-1 text-[11px] ${
              row.kind === k ? "bg-tg-button text-tg-buttonText" : "bg-tg-bg"
            }`}
          >
            {k === "expense" ? "Расход" : k === "income" ? "Доход" : "Пропуск"}
          </button>
        ))}
      </div>
      {row.kind !== "skip" && (
        <select
          value={row.category_id}
          onChange={(e) => onChange({ ...row, category_id: e.target.value as UUID })}
          className="mt-2 w-full bg-transparent outline-none"
        >
          <option value="">— категория —</option>
          {cats.filter((c) => !c.is_archived).map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      )}
    </li>
  );
}

function buildDraft(
  preview: ImportPreviewResponse,
  mapping: Mapping,
): DraftRow[] {
  return preview.rows.map((row) => {
    const cell = (k: string) => (k && row.cells?.[k] != null ? String(row.cells[k]) : "");
    const rawAmount = cell(mapping.amount).replace(/\s+/g, "").replace(",", ".");
    const num = Number(rawAmount);
    const kind: "expense" | "income" =
      Number.isFinite(num) && num < 0 ? "expense" : "income";
    return {
      date: parseDate(cell(mapping.date)),
      amount: Number.isFinite(num) ? Math.abs(num).toFixed(2) : "",
      description: cell(mapping.description),
      counterparty: cell(mapping.counterparty),
      kind,
      category_id: "",
    };
  });
}

function parseDate(s: string): string {
  if (!s) return "";
  const m = s.match(/^(\d{2})\.(\d{2})\.(\d{4})/);
  if (m) return `${m[3]}-${m[2]}-${m[1]}T12:00:00+00:00`;
  const d = dayjs(s);
  return d.isValid() ? d.toISOString() : "";
}
