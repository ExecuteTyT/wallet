// TypeScript mirror of the backend Pydantic schemas. Kept hand-written for
// the MVP; once OpenAPI codegen is wired in we'll regenerate this.

export type UUID = string;
export type Money = string; // "350.00"

export type AccountType =
  | "asset"
  | "liability"
  | "equity"
  | "income"
  | "expense"
  | "envelope";

export type AccountSubtype =
  | "bank"
  | "cash"
  | "card"
  | "debt_owed_to_me"
  | "debt_i_owe"
  | "goal"
  | "category";

export type TxType =
  | "expense"
  | "income"
  | "transfer"
  | "adjustment"
  | "goal_topup"
  | "debt_payment";

export type TxSource =
  | "manual"
  | "yookassa"
  | "import_csv"
  | "import_pdf"
  | "reconciliation"
  | "recurring";

export type PostingSide = "debit" | "credit";

export type CategoryKind = "income" | "expense";

export interface User {
  id: UUID;
  tg_id: number;
  first_name: string | null;
  last_name: string | null;
  language_code: string | null;
}

export interface AuthMeResponse {
  user: User;
  is_new: boolean;
  accounts_count: number;
  onboarded: boolean;
}

export interface Account {
  id: UUID;
  name: string;
  type: AccountType;
  subtype: AccountSubtype | null;
  currency: string;
  opening_balance: Money;
  current_balance: Money;
  counterparty: string | null;
  is_archived: boolean;
  sort_order: number;
}

export interface Category {
  id: UUID;
  name: string;
  kind: CategoryKind;
  parent_id: UUID | null;
  icon: string | null;
  color: string | null;
  is_archived: boolean;
  sort_order: number;
}

export interface Project {
  id: UUID;
  code: string;
  name: string;
  color: string | null;
  icon: string | null;
  is_active: boolean;
}

export interface Posting {
  account_id: UUID;
  account_name: string;
  side: PostingSide;
  amount: Money;
}

export interface Transaction {
  id: UUID;
  type: TxType;
  source: TxSource;
  amount: Money;
  currency: string;
  occurred_at: string; // ISO 8601
  description: string | null;
  project_id: UUID | null;
  counterparty: string | null;
  external_id: string | null;
  created_at: string;
  postings: Posting[];
}

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}

export interface IncomeExpense {
  income: Money;
  expense: Money;
  save_rate: string; // 0..1 with 4 dp
}

export interface DashboardResponse {
  free_money: Money;
  month: IncomeExpense;
  accounts: Account[];
  recent_transactions: Transaction[];
}

export interface CategoryBucket {
  category_id: UUID | null;
  name: string;
  color: string | null;
  total: Money;
}

export interface ProjectBucket {
  project_id: UUID | null;
  code: string | null;
  name: string;
  color: string | null;
  total: Money;
}

export interface TimelinePoint {
  period: string;
  income: Money;
  expense: Money;
}

export interface BalancePoint {
  date: string;
  balance: Money;
}

export type GoalStatus = "active" | "completed" | "cancelled";

export interface Goal {
  id: UUID;
  envelope_account_id: UUID;
  name: string;
  target_amount: Money;
  target_date: string | null;
  status: GoalStatus;
  icon: string | null;
  color: string | null;
  current_balance: Money;
  created_at: string;
}

export interface GoalProgress {
  current: Money;
  target: Money;
  percent: string;
  eta_months: number | null;
  avg_monthly: Money;
}

export interface IntegrationRead {
  id: UUID;
  kind: string;
  is_active: boolean;
  target_account_id: UUID | null;
  project_id: UUID | null;
  last_sync_at: string | null;
  created_at: string;
  shop_id_masked: string | null;
}

export interface ImportPreviewRow {
  index: number;
  cells: Record<string, unknown>;
  raw: unknown[];
}

export interface ImportPreviewResponse {
  encoding: string;
  delimiter: string;
  headers: string[];
  rows: ImportPreviewRow[];
  suggested_mapping: Record<string, string>;
  filename: string;
}

export interface ImportCommitResponse {
  imported: number;
  skipped: number;
  errors: string[];
}

export interface ReconcileResponse {
  expected: Money;
  actual: Money;
  delta: Money;
  adjustment_tx_id: UUID | null;
  reconciliation_id: UUID;
}
