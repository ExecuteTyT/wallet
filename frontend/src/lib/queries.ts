// Centralized query keys + thin wrappers around `api()`.

import { api } from "./api";
import type {
  Account,
  AuthMeResponse,
  BalancePoint,
  Category,
  CategoryBucket,
  CategoryKind,
  DashboardResponse,
  Goal,
  GoalProgress,
  ImportCommitResponse,
  ImportPreviewResponse,
  IncomeExpense,
  IntegrationRead,
  ReconcileResponse,
  Page,
  Project,
  ProjectBucket,
  TimelinePoint,
  Transaction,
  UUID,
} from "./types";

export const queryKeys = {
  authMe: ["auth", "me"] as const,
  accounts: () => ["accounts"] as const,
  account: (id: UUID) => ["accounts", id] as const,
  balance: (id: UUID) => ["accounts", id, "balance"] as const,
  categories: (kind?: CategoryKind) => ["categories", kind ?? "all"] as const,
  projects: () => ["projects"] as const,
  transactions: (filters: Record<string, unknown> = {}) => ["transactions", filters] as const,
  transaction: (id: UUID) => ["transactions", id] as const,
  dashboard: () => ["dashboard"] as const,
  analytics: (kind: string, params: Record<string, unknown> = {}) =>
    ["analytics", kind, params] as const,
  goals: () => ["goals"] as const,
  goal: (id: UUID) => ["goals", id] as const,
  goalProgress: (id: UUID) => ["goals", id, "progress"] as const,
  integrations: () => ["integrations"] as const,
};

// Auth
export const fetchMe = () => api<AuthMeResponse>("/v1/auth/me");

export const updateMe = (body: { onboarded?: boolean }) =>
  api<AuthMeResponse>("/v1/auth/me", { method: "PATCH", body });

// Accounts
export const fetchAccounts = (includeArchived = false) =>
  api<Account[]>("/v1/accounts", { query: { include_archived: includeArchived } });
export const fetchAccount = (id: UUID) => api<Account>(`/v1/accounts/${id}`);

export interface UpdateAccountBody {
  name?: string;
  subtype?: string | null;
  opening_balance?: string;
  counterparty?: string | null;
  sort_order?: number;
  is_archived?: boolean;
}

export const updateAccount = (id: UUID, body: UpdateAccountBody) =>
  api<Account>(`/v1/accounts/${id}`, { method: "PATCH", body });

export const archiveAccount = (id: UUID) =>
  api<void>(`/v1/accounts/${id}`, { method: "DELETE" });

export interface CreateAccountBody {
  name: string;
  type: string;
  subtype?: string | null;
  opening_balance?: string;
  counterparty?: string | null;
}

export const createAccount = (body: CreateAccountBody) =>
  api<Account>("/v1/accounts", { method: "POST", body });

// Categories
export const fetchCategories = (kind?: CategoryKind) =>
  api<Category[]>("/v1/categories", { query: { kind } });

export const archiveCategory = (id: UUID) =>
  api<void>(`/v1/categories/${id}`, { method: "DELETE" });

// Projects
export const fetchProjects = () => api<Project[]>("/v1/projects");

// Transactions
export interface TxFilters {
  from?: string;
  to?: string;
  type?: string;
  account_id?: UUID;
  category_id?: UUID;
  project_id?: UUID;
  q?: string;
  limit?: number;
  cursor?: string | null;
}

export const fetchTransactions = (filters: TxFilters = {}) =>
  api<Page<Transaction>>("/v1/transactions", {
    query: filters as Record<string, string | number | boolean | undefined | null>,
  });

export const fetchTransaction = (id: UUID) => api<Transaction>(`/v1/transactions/${id}`);

export interface CreateTxBody {
  type: "expense" | "income";
  amount: string;
  occurred_at: string;
  account_id: UUID;
  category_id: UUID;
  description?: string | null;
  project_id?: UUID | null;
  counterparty?: string | null;
}

export const createTransaction = (body: CreateTxBody) =>
  api<Transaction>("/v1/transactions", { method: "POST", body });

export interface CreateTransferBody {
  amount: string;
  occurred_at: string;
  from_account_id: UUID;
  to_account_id: UUID;
  description?: string | null;
}

export const createTransfer = (body: CreateTransferBody) =>
  api<Transaction>("/v1/transactions/transfer", { method: "POST", body });

export interface UpdateTxBody {
  amount?: string;
  occurred_at?: string;
  account_id?: UUID;
  category_id?: UUID;
  description?: string | null;
  project_id?: UUID | null;
  from_account_id?: UUID;
  to_account_id?: UUID;
}

export const updateTransaction = (id: UUID, body: UpdateTxBody) =>
  api<Transaction>(`/v1/transactions/${id}`, { method: "PATCH", body });

export const deleteTransaction = (id: UUID) =>
  api<void>(`/v1/transactions/${id}`, { method: "DELETE" });

// Dashboard / Analytics
export const fetchDashboard = () => api<DashboardResponse>("/v1/dashboard");

export interface PeriodQuery {
  from?: string;
  to?: string;
  [k: string]: string | number | boolean | null | undefined;
}

export const fetchExpenseByCategory = (q: PeriodQuery = {}) =>
  api<CategoryBucket[]>("/v1/analytics/expense-by-category", { query: q });

export const fetchIncomeBySource = (q: PeriodQuery = {}) =>
  api<CategoryBucket[]>("/v1/analytics/income-by-source", { query: q });

export const fetchIncomeByProject = (q: PeriodQuery = {}) =>
  api<ProjectBucket[]>("/v1/analytics/income-by-project", { query: q });

export const fetchIncomeVsExpense = (n = 6) =>
  api<TimelinePoint[]>("/v1/analytics/income-vs-expense", { query: { n } });

export const fetchBalanceTimeline = (q: PeriodQuery & { account_id?: UUID } = {}) =>
  api<BalancePoint[]>("/v1/analytics/balance-timeline", { query: q });

export const fetchAnalyticsSummary = (q: PeriodQuery = {}) =>
  api<IncomeExpense>("/v1/analytics/summary", { query: q });

// Goals
export const fetchGoals = () => api<Goal[]>("/v1/goals");
export const fetchGoal = (id: UUID) => api<Goal>(`/v1/goals/${id}`);
export const fetchGoalProgress = (id: UUID) =>
  api<GoalProgress>(`/v1/goals/${id}/progress`);

export interface CreateGoalBody {
  name: string;
  target_amount: string;
  target_date?: string | null;
  icon?: string | null;
  color?: string | null;
}

export const createGoal = (body: CreateGoalBody) =>
  api<Goal>("/v1/goals", { method: "POST", body });

export const updateGoal = (
  id: UUID,
  body: Partial<CreateGoalBody> & { status?: string },
) => api<Goal>(`/v1/goals/${id}`, { method: "PATCH", body });

export const deleteGoal = (id: UUID) =>
  api<void>(`/v1/goals/${id}`, { method: "DELETE" });

export const topupGoal = (
  id: UUID,
  body: { amount: string; from_account_id: UUID; description?: string | null },
) => api<Goal>(`/v1/goals/${id}/topup`, { method: "POST", body });

export const withdrawGoal = (
  id: UUID,
  body: { amount: string; to_account_id: UUID; description?: string | null },
) => api<Goal>(`/v1/goals/${id}/withdraw`, { method: "POST", body });

// Integrations
export const fetchIntegrations = () =>
  api<IntegrationRead[]>("/v1/integrations");

export interface YookassaIntegrationBody {
  shop_id: string;
  secret_key: string;
  target_account_id?: UUID | null;
  project_id?: UUID | null;
}

export const upsertYookassaIntegration = (body: YookassaIntegrationBody) =>
  api<IntegrationRead>("/v1/integrations/yookassa", { method: "POST", body });

export const deactivateIntegration = (id: UUID) =>
  api<void>(`/v1/integrations/${id}`, { method: "DELETE" });

// Import
export const previewImport = (file: File) => {
  const fd = new FormData();
  fd.append("file", file);
  return api<ImportPreviewResponse>("/v1/transactions/import/preview", {
    method: "POST",
    formData: fd,
  });
};

export interface CommitImportRow {
  date: string;
  amount: string;
  description?: string | null;
  counterparty?: string | null;
  kind: "expense" | "income" | "skip";
  category_id?: UUID | null;
}

export const commitImport = (body: {
  filename: string;
  account_id: UUID;
  dedupe: boolean;
  rows: CommitImportRow[];
}) =>
  api<ImportCommitResponse>("/v1/transactions/import/commit", {
    method: "POST",
    body,
  });

// Reconcile
export const reconcileAccount = (
  accountId: UUID,
  body: { actual: string; delta_category_id?: UUID | null; note?: string | null },
) =>
  api<ReconcileResponse>(`/v1/accounts/${accountId}/reconcile`, {
    method: "POST",
    body,
  });

// Export: returns the URL so the UI can download via <a href>.
export const exportAllUrl = (): string => {
  const base = import.meta.env.VITE_API_BASE_URL ?? "";
  return `${base}/v1/export/all`;
};
