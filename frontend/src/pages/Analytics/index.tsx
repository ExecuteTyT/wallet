import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import Big from "big.js";
import { PeriodSelector } from "@/components/PeriodSelector";
import { rangeForPeriod, type PeriodKey } from "@/lib/periods";
import {
  fetchAnalyticsSummary,
  fetchBalanceTimeline,
  fetchExpenseByCategory,
  fetchIncomeByProject,
  fetchIncomeVsExpense,
  queryKeys,
} from "@/lib/queries";
import { formatMoney } from "@/lib/format";
import dayjs from "dayjs";

const PALETTE = [
  "#3b82f6",
  "#10b981",
  "#f59e0b",
  "#ef4444",
  "#a855f7",
  "#06b6d4",
  "#84cc16",
  "#ec4899",
  "#64748b",
];

function colorFor(i: number, override?: string | null) {
  return override || PALETTE[i % PALETTE.length];
}

interface Bucket {
  name: string;
  total: string;
  color?: string | null;
}

function groupSmall(buckets: Bucket[], thresholdPct = 0.02): Bucket[] {
  const total = buckets.reduce((acc, b) => acc.plus(b.total), new Big(0));
  if (total.lte(0)) return buckets;
  const big: Bucket[] = [];
  let small = new Big(0);
  for (const b of buckets) {
    const ratio = new Big(b.total).div(total);
    if (ratio.lt(thresholdPct)) {
      small = small.plus(b.total);
    } else {
      big.push(b);
    }
  }
  if (small.gt(0)) {
    big.push({ name: "Прочее", total: small.toFixed(2) });
  }
  return big;
}

export function Analytics() {
  const [period, setPeriod] = useState<PeriodKey>("month");
  const range = useMemo(() => rangeForPeriod(period), [period]);
  const params = useMemo(
    () => ({ from: range.from, to: range.to } as Record<string, unknown>),
    [range.from, range.to],
  );

  const summary = useQuery({
    queryKey: queryKeys.analytics("summary", params),
    queryFn: () => fetchAnalyticsSummary(range),
  });
  const expenses = useQuery({
    queryKey: queryKeys.analytics("expense-by-category", params),
    queryFn: () => fetchExpenseByCategory(range),
  });
  const projects = useQuery({
    queryKey: queryKeys.analytics("income-by-project", params),
    queryFn: () => fetchIncomeByProject(range),
  });
  const ivse = useQuery({
    queryKey: queryKeys.analytics("ive", { n: 6 }),
    queryFn: () => fetchIncomeVsExpense(6),
  });
  const balance = useQuery({
    queryKey: queryKeys.analytics("balance", params),
    queryFn: () => fetchBalanceTimeline(range),
  });

  const expenseChart = useMemo(
    () => groupSmall(expenses.data?.map((b) => ({ name: b.name, total: b.total })) ?? []),
    [expenses.data],
  );
  const projectChart = useMemo(
    () =>
      groupSmall(
        projects.data?.map((b) => ({ name: b.name, total: b.total, color: b.color })) ?? [],
      ),
    [projects.data],
  );

  const ivseData =
    ivse.data?.map((p) => ({
      period: p.period.split("-")[1] ?? p.period,
      Доход: Number(p.income),
      Расход: Number(p.expense),
    })) ?? [];

  const balanceData =
    balance.data?.map((p) => ({
      date: dayjs(p.date).format("D MMM"),
      Баланс: Number(p.balance),
    })) ?? [];

  const tooltipStyle: React.CSSProperties = {
    backgroundColor: "var(--tg-theme-bg-color, #fff)",
    border: "1px solid var(--tg-theme-hint-color, #ccc)",
    fontSize: 12,
    borderRadius: 8,
  };

  return (
    <div className="flex min-h-full flex-col pb-20">
      <header className="px-4 pt-4">
        <h1 className="text-lg font-semibold">Аналитика</h1>
      </header>

      <section className="mx-4 mt-3">
        <PeriodSelector value={period} onChange={setPeriod} />
      </section>

      <section className="mx-4 mt-3 grid grid-cols-3 gap-2 text-center">
        <Stat label="Доход" value={formatMoney(summary.data?.income ?? "0")} cls="text-green-500" />
        <Stat label="Расход" value={formatMoney(summary.data?.expense ?? "0")} cls="text-red-500" />
        <Stat
          label="Save rate"
          value={
            summary.data
              ? `${new Big(summary.data.save_rate).times(100).toFixed(0)}%`
              : "—"
          }
          cls=""
        />
      </section>

      <ChartSection title="Расходы по категориям" empty={expenseChart.length === 0}>
        <ResponsiveContainer width="100%" height={220}>
          <PieChart>
            <Pie
              data={expenseChart.map((b) => ({ name: b.name, value: Number(b.total) }))}
              dataKey="value"
              nameKey="name"
              outerRadius={80}
              label={({ name }) => name}
              labelLine={false}
            >
              {expenseChart.map((_, i) => (
                <Cell key={i} fill={PALETTE[i % PALETTE.length]} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={tooltipStyle}
              formatter={(v: number) => formatMoney(v)}
            />
          </PieChart>
        </ResponsiveContainer>
      </ChartSection>

      <ChartSection title="Доходы по проектам" empty={projectChart.length === 0}>
        <ResponsiveContainer width="100%" height={220}>
          <PieChart>
            <Pie
              data={projectChart.map((b) => ({ name: b.name, value: Number(b.total) }))}
              dataKey="value"
              nameKey="name"
              outerRadius={80}
              label={({ name }) => name}
              labelLine={false}
            >
              {projectChart.map((b, i) => (
                <Cell key={i} fill={colorFor(i, b.color)} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={tooltipStyle}
              formatter={(v: number) => formatMoney(v)}
            />
          </PieChart>
        </ResponsiveContainer>
      </ChartSection>

      <ChartSection title="Доход vs расход (6 мес)" empty={ivseData.length === 0}>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={ivseData} margin={{ top: 10, right: 8, left: 8, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--tg-theme-hint-color, #ddd)" opacity={0.4} />
            <XAxis dataKey="period" fontSize={11} stroke="var(--tg-theme-hint-color, #999)" />
            <YAxis fontSize={11} stroke="var(--tg-theme-hint-color, #999)" />
            <Tooltip
              contentStyle={tooltipStyle}
              formatter={(v: number) => formatMoney(v)}
            />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Bar dataKey="Доход" fill="#10b981" />
            <Bar dataKey="Расход" fill="#ef4444" />
          </BarChart>
        </ResponsiveContainer>
      </ChartSection>

      <ChartSection title="Баланс по дням" empty={balanceData.length < 2}>
        <ResponsiveContainer width="100%" height={220}>
          <LineChart data={balanceData} margin={{ top: 10, right: 8, left: 8, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--tg-theme-hint-color, #ddd)" opacity={0.4} />
            <XAxis dataKey="date" fontSize={11} stroke="var(--tg-theme-hint-color, #999)" />
            <YAxis fontSize={11} stroke="var(--tg-theme-hint-color, #999)" />
            <Tooltip
              contentStyle={tooltipStyle}
              formatter={(v: number) => formatMoney(v)}
            />
            <Line
              type="monotone"
              dataKey="Баланс"
              stroke="var(--tg-theme-button-color, #3b82f6)"
              strokeWidth={2}
              dot={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </ChartSection>
    </div>
  );
}

function Stat({ label, value, cls }: { label: string; value: string; cls: string }) {
  return (
    <div className="rounded-xl bg-tg-secondaryBg p-3">
      <p className="text-[11px] text-tg-hint">{label}</p>
      <p className={`mt-1 text-sm font-semibold tabular-nums ${cls}`}>{value}</p>
    </div>
  );
}

function ChartSection({
  title,
  empty,
  children,
}: {
  title: string;
  empty: boolean;
  children: React.ReactNode;
}) {
  return (
    <section className="mx-4 mt-4 rounded-2xl bg-tg-secondaryBg p-3">
      <h2 className="mb-2 text-sm font-semibold">{title}</h2>
      {empty ? (
        <p className="py-6 text-center text-sm text-tg-hint">Нет данных за период</p>
      ) : (
        children
      )}
    </section>
  );
}
