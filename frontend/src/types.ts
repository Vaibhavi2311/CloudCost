export type Role = "admin" | "analyst" | "viewer";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string | null;
}

export interface Account {
  id: number;
  name: string;
  aws_account_id: string;
  region: string;
  connection_type: "demo" | "role" | "access_key" | string;
  role_arn: string | null;
  external_id_configured: boolean;
  is_demo: boolean;
  read_only: boolean;
  status: string;
  status_message: string;
  last_scanned_at: string | null;
  credential_hint: string | null;
  has_credentials: boolean;
  resource_count: number;
  created_at: string | null;
}

export interface Resource {
  id: number;
  resource_id: string;
  resource_type: "ec2" | "ebs" | string;
  name: string;
  region: string;
  state: string;
  instance_type: string | null;
  volume_type: string | null;
  size_gb: number | null;
  attached: boolean;
  monthly_cost: number;
  cpu_avg: number | null;
  cpu_p95: number | null;
  network_gb: number | null;
  age_days: number;
  tags: Record<string, string>;
  spec: Record<string, unknown>;
  is_demo: boolean;
  scanned_at: string | null;
}

export interface Recommendation {
  id: number;
  finding_id: number;
  account_id: number;
  action_type: string;
  title: string;
  summary: string;
  explanation: string;
  impact: string;
  recommended_steps: string[];
  current_config: Record<string, unknown>;
  recommended_config: Record<string, unknown>;
  estimated_monthly_savings: number;
  estimated_annual_savings: number;
  confidence: number;
  risk: string;
  ai_generated: boolean;
  ai_provider: string;
  ai_model: string;
  validation_status: string;
  validation_notes: string[];
  status: string;
  created_at: string | null;
  rule_id: string;
  severity: string;
  evidence: Record<string, unknown>;
  resource: Resource | null;
}

export interface ActionRequest {
  id: number;
  recommendation_id: number;
  requested_by: string;
  requested_at: string | null;
  decided_by: string | null;
  decided_at: string | null;
  decision: string | null;
  decision_reason: string;
  status: string;
  dry_run: boolean;
  result: Record<string, unknown>;
  executed_at: string | null;
  executed_by: string | null;
  recommendation: Recommendation | null;
}

export interface ApprovalItem {
  recommendation: Recommendation;
  request: ActionRequest | null;
}

export interface AuditEntry {
  id: number;
  actor_email: string;
  actor_role: string;
  action: string;
  entity_type: string;
  entity_id: string;
  status: string;
  details: Record<string, unknown>;
  ip_address: string;
  created_at: string | null;
}

export interface ForecastPoint {
  month: string;
  forecast: number;
  lower: number;
  upper: number;
}

export interface Forecast {
  history: { month: string; amount: number }[];
  forecast: ForecastPoint[];
  annual_total: number;
  monthly_average: number;
  trend: string;
  r2: number;
  model: string;
  horizon_months: number;
}

export interface Overview {
  account: Account;
  demo_mode: boolean;
  ai: { enabled: boolean; provider: string; model: string };
  spend: {
    month_to_date: number;
    previous_month: number;
    change_percent: number;
    series: { date: string; amount: number }[];
  };
  services: { service: string; amount: number; share: number }[];
  savings: {
    open_monthly_waste: number;
    pending_monthly_savings: number;
    realized_monthly_savings: number;
    open_findings: number;
    annual_projection: number;
  };
  inventory: {
    ec2: number;
    ebs: number;
    monthly_run_rate: number;
    unattached_volumes: number;
    idle_instances: number;
    regions: string[];
  };
  findings: {
    by_severity: Record<string, { count: number; waste: number }>;
    by_rule: { rule_id: string; count: number; waste: number }[];
  };
  forecast: {
    annual_total: number;
    monthly_average: number;
    trend: string;
    model: string;
    next_months: ForecastPoint[];
  };
  recent_activity: AuditEntry[];
}

export interface AiResponse {
  action: string;
  explanation: string;
  impact: string;
  steps: string[];
  provider: string;
  model: string;
  ai_generated: boolean;
  validation_notes: string[];
  data?: {
    biggest: { service: string; delta: number; change_percent: number };
    services: { service: string; recent: number; previous: number; delta: number; change_percent: number }[];
    window: string;
  };
}

export interface Meta {
  name: string;
  version: string;
  environment: string;
  demo_mode: boolean;
  real_execution_allowed: boolean;
  max_single_action_savings: number;
  thresholds: {
    idle_cpu_percent: number;
    oversized_p95_cpu_percent: number;
    utilization_window_days: number;
  };
  ai: { enabled: boolean; provider: string; model: string };
  rules: { id: string; category: string; title: string; description: string }[];
}
