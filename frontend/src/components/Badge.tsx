import { Bot, ShieldCheck } from "lucide-react";

const TONES: Record<string, string> = {
  high: "bg-rose-50 text-rose-700 ring-1 ring-rose-200",
  critical: "bg-rose-50 text-rose-700 ring-1 ring-rose-200",
  medium: "bg-amber-50 text-amber-700 ring-1 ring-amber-200",
  low: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200",
  info: "bg-sky-50 text-sky-700 ring-1 ring-sky-200",
  neutral: "bg-slate-100 text-slate-600 ring-1 ring-slate-200",
  brand: "bg-brand-50 text-brand-700 ring-1 ring-brand-200",
  danger: "bg-rose-600 text-white",
  success: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200",
  warning: "bg-amber-50 text-amber-700 ring-1 ring-amber-200",
};

const STATUS_MAP: Record<string, string> = {
  pending_approval: "warning",
  pending: "warning",
  approved: "info",
  executed: "success",
  rejected: "neutral",
  resolved: "success",
  open: "warning",
  blocked: "danger",
  failed: "danger",
  superseded: "neutral",
  connected: "success",
  error: "danger",
  deleted: "neutral",
};

export function Badge({
  children,
  tone = "neutral",
  className = "",
}: {
  children: React.ReactNode;
  tone?: keyof typeof TONES | string;
  className?: string;
}) {
  return <span className={`chip ${TONES[tone] || TONES.neutral} ${className}`}>{children}</span>;
}

export function StatusBadge({ status }: { status: string }) {
  const tone = STATUS_MAP[status] || "neutral";
  return <Badge tone={tone}>{status.replace(/_/g, " ")}</Badge>;
}

export function RiskBadge({ risk }: { risk: string }) {
  return (
    <Badge tone={risk === "high" ? "high" : risk === "medium" ? "medium" : "low"}>
      <ShieldCheck className="h-3 w-3" /> {risk} risk
    </Badge>
  );
}

export function AiBadge({ provider, generated }: { provider: string; generated: boolean }) {
  return (
    <Badge tone={generated ? "brand" : "neutral"}>
      <Bot className="h-3 w-3" />
      {generated ? `${provider}` : "rule-based text"}
    </Badge>
  );
}
