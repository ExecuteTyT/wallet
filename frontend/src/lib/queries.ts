// Centralized query keys + thin wrappers around `api()`.

import { api } from "./api";
import type {
  Account,
  AuthMeResponse,
  Category,
  CategoryKind,
  Page,
  Project,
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
