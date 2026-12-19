export const currency = (value: number, digits = 0): string =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  }).format(value ?? 0);

export const compactCurrency = (value: number): string => {
  const abs = Math.abs(value);
  if (abs >= 1_000_000) return `$${(value / 1_000_000).toFixed(1)}M`;
  if (abs >= 1_000) return `$${(value / 1_000).toFixed(1)}k`;
  return `$${value.toFixed(0)}`;
};

export const percent = (value: number): string => `${value > 0 ? "+" : ""}${value.toFixed(1)}%`;

export const shortDate = (value: string | null | undefined): string => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric" });
};

export const dateTime = (value: string | null | undefined): string => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
};

export const relativeTime = (value: string | null | undefined): string => {
  if (!value) return "never";
  const date = new Date(value);
  const seconds = Math.round((Date.now() - date.getTime()) / 1000);
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.round(seconds / 60)} min ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)} h ago`;
  return `${Math.round(seconds / 86400)} d ago`;
};

export const ruleLabel = (rule: string): string =>
  ({
    EBS_UNATTACHED: "Unattached volume",
    EBS_GP2_TO_GP3: "gp2 → gp3",
    EC2_IDLE: "Idle instance",
    EC2_OVERSIZED: "Oversized instance",
    EC2_STOPPED_WITH_DISK: "Stopped with disk",
    EC2_OLD_GENERATION: "Old generation",
  })[rule] || rule;

export const actionLabel = (action: string): string =>
  ({
    stop: "Stop instance",
    modify: "Resize instance",
    migrate_volume_type: "Migrate volume",
    snapshot_and_delete: "Snapshot + delete",
  })[action] || action;

export const titleCase = (value: string): string =>
  value.replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
