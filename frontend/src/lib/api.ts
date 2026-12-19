import type {
  Account,
  AiResponse,
  ApprovalItem,
  AuditEntry,
  Forecast,
  Meta,
  Overview,
  Recommendation,
  Resource,
  User,
} from "../types";

const BASE = import.meta.env.VITE_API_BASE_URL || "/api";
export const TOKEN_KEY = "cci_token";
export const ACCOUNT_KEY = "cci_account_id";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${BASE}${path}`, { ...init, headers });
  if (response.status === 401) {
    clearSession();
    window.dispatchEvent(new Event("cci:unauthorized"));
  }
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) detail = body.detail.map((item: { msg: string }) => item.msg).join(", ");
    } catch {
      /* keep the status message */
    }
    throw new ApiError(response.status, detail);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

async function download(path: string, fallbackName: string): Promise<void> {
  const headers = new Headers();
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${BASE}${path}`, { headers });
  if (!response.ok) throw new ApiError(response.status, "Download failed.");
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = match?.[1] || fallbackName;
  link.click();
  URL.revokeObjectURL(url);
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export const api = {
  login: (email: string, password: string) =>
    request<LoginResponse>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  me: () => request<User>("/auth/me"),
  meta: () => request<Meta>("/meta"),
  users: () => request<User[]>("/auth/users"),

  accounts: () => request<Account[]>("/accounts"),
  account: (id: number) => request<Account>(`/accounts/${id}`),
  createAccount: (payload: Record<string, unknown>) =>
    request<Account>("/accounts", { method: "POST", body: JSON.stringify(payload) }),
  deleteAccount: (id: number) => request<void>(`/accounts/${id}`, { method: "DELETE" }),
  scan: (id: number) =>
    request<{
      account_id: number;
      provider: string;
      ec2_scanned: number;
      ebs_scanned: number;
      findings_created: number;
      findings_resolved: number;
      recommendations: number;
      billing_rows: number;
      warnings: string[];
      scanned_at: string | null;
    }>(`/accounts/${id}/scan`, { method: "POST" }),

  overview: (accountId?: number) =>
    request<Overview>(`/dashboard/overview${accountId ? `?account_id=${accountId}` : ""}`),
  forecast: (accountId?: number, horizon = 12) =>
    request<Forecast>(`/dashboard/forecast?horizon=${horizon}${accountId ? `&account_id=${accountId}` : ""}`),

  resources: (params: Record<string, string | number | undefined>) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== "") query.set(key, String(value));
    });
    return request<{ items: Resource[]; total: number; page: number; pages: number; page_size: number }>(
      `/resources?${query.toString()}`,
    );
  },
  resource: (id: number) => request<{ resource: Resource; findings: unknown[]; recommendations: Recommendation[] }>(`/resources/${id}`),

  recommendations: (accountId?: number, status?: string) => {
    const query = new URLSearchParams();
    if (accountId) query.set("account_id", String(accountId));
    if (status) query.set("status", status);
    return request<{ items: Recommendation[]; count: number; total_monthly_savings: number }>(
      `/recommendations?${query.toString()}`,
    );
  },

  approvals: (accountId?: number) =>
    request<{ items: ApprovalItem[]; count: number; total_monthly_savings: number }>(
      `/approvals${accountId ? `?account_id=${accountId}` : ""}`,
    ),
  approvalHistory: (limit = 50) => request<ActionRequestList>(`/approvals/history?limit=${limit}`),
  approve: (id: number, reason: string) =>
    request(`/approvals/${id}/approve`, { method: "POST", body: JSON.stringify({ reason }) }),
  reject: (id: number, reason: string) =>
    request(`/approvals/${id}/reject`, { method: "POST", body: JSON.stringify({ reason }) }),
  execute: (id: number, dryRun: boolean, confirmation?: string) =>
    request<{ executed: boolean; dry_run: boolean; mode: string | null; result: Record<string, unknown> }>(
      `/approvals/${id}/execute`,
      { method: "POST", body: JSON.stringify({ dry_run: dryRun, confirmation: confirmation || null }) },
    ),

  auditLogs: (limit = 100, offset = 0, action?: string) => {
    const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (action) query.set("action", action);
    return request<{ items: AuditEntry[]; total: number }>(`/audit-logs?${query.toString()}`);
  },

  aiSummary: (accountId?: number) =>
    request<AiResponse>(`/ai/spend-summary${accountId ? `?account_id=${accountId}` : ""}`, { method: "POST" }),
  aiSpike: (accountId?: number, windowDays = 7) =>
    request<AiResponse>(
      `/ai/cost-spike?window_days=${windowDays}${accountId ? `&account_id=${accountId}` : ""}`,
      { method: "POST" },
    ),
  aiStatus: () => request<{ enabled: boolean; provider: string; model: string; demo_mode: boolean; real_execution_allowed: boolean }>("/ai/status"),

  reportData: (accountId: number) => request<ReportData>(`/reports/${accountId}/data`),
  reportNarrative: (accountId: number) =>
    request<AiResponse>(`/reports/${accountId}/narrative`, { method: "POST" }),
  downloadCsv: (accountId: number) => download(`/reports/${accountId}/csv`, `cloud-cost-report-${accountId}.csv`),
  downloadPdf: (accountId: number) => download(`/reports/${accountId}/pdf`, `cloud-cost-report-${accountId}.pdf`),
};

export type ActionRequestList = import("../types").ActionRequest[];

export interface ReportData {
  account: {
    name: string;
    account_id: string;
    region: string;
    connection_type: string;
    is_demo: boolean;
    last_scanned_at: string | null;
  };
  summary: {
    month_to_date: number;
    previous_month: number;
    change_percent: number;
    identified_monthly_waste: number;
    generated_on: string;
  };
  savings: { open_monthly_waste: number; pending_monthly_savings: number; realized_monthly_savings: number; open_findings: number };
  findings: {
    resource_id: string;
    resource_type: string;
    name: string;
    region: string;
    rule: string;
    severity: string;
    action: string;
    monthly_waste: number;
    monthly_savings: number;
    annual_savings: number;
    status: string;
    ai_provider: string;
  }[];
  forecast: Forecast;
  generated_at: string;
}
