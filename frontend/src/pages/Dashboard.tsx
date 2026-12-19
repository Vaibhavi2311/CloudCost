import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Bot,
  CheckCircle2,
  Cloud,
  Coins,
  HardDrive,
  RefreshCw,
  Server,
  Sparkles,
  TrendingDown,
  Wallet,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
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
import { AiBadge, Badge } from "../components/Badge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { InsightCard } from "../components/InsightCard";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { useAuth } from "../context/AuthContext";
import { useAccounts } from "../context/AccountContext";
import { api } from "../lib/api";
import { compactCurrency, currency, dateTime, percent, ruleLabel } from "../lib/format";
import type { AiResponse, Overview } from "../types";

const PIE_COLORS = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#f43f5e", "#8b5cf6", "#64748b", "#14b8a6"];

export default function Dashboard() {
  const { user } = useAuth();
  const { accountId, accounts, loading: accountsLoading } = useAccounts();
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);
  const [scanNote, setScanNote] = useState<string | null>(null);
  const [ai, setAi] = useState<AiResponse | null>(null);
  const [aiBusy, setAiBusy] = useState<"summary" | "spike" | null>(null);

  const load = useCallback(async () => {
    if (!accountId) {
      setOverview(null);
      return;
    }
    try {
      setOverview(await api.overview(accountId));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the dashboard.");
    }
  }, [accountId]);

  useEffect(() => {
    void load();
  }, [load]);

  const runScan = async () => {
    if (!accountId) return;
    setScanning(true);
    setScanNote(null);
    try {
      const result = await api.scan(accountId);
      setScanNote(
        `Scan complete: ${result.ec2_scanned} EC2 and ${result.ebs_scanned} EBS resources, ${result.findings_created} new findings.`,
      );
      await load();
    } catch (err) {
      setScanNote(err instanceof Error ? err.message : "Scan failed.");
    } finally {
      setScanning(false);
    }
  };

  const explain = async (kind: "summary" | "spike") => {
    setAiBusy(kind);
    try {
      const result = kind === "summary" ? await api.aiSummary(accountId) : await api.aiSpike(accountId);
      setAi(result);
    } catch (err) {
      setAi({
        action: kind,
        explanation: err instanceof Error ? err.message : "The AI request failed.",
        impact: "",
        steps: [],
        provider: "error",
        model: "",
        ai_generated: false,
        validation_notes: [],
      });
    } finally {
      setAiBusy(null);
    }
  };

  if (accountsLoading) return <Loading label="Loading accounts" />;
  if (!accountsLoading && accounts.length === 0) {
    return (
      <div className="card">
        <EmptyState
          icon={<Cloud className="h-5 w-5" />}
          title="No AWS account connected"
          description="Connect an account with a read-only IAM role, or add a demo account to explore the platform with synthetic data."
          action={
            user?.role === "admin" ? (
              <Link to="/accounts" className="btn-primary">
                Add an account
              </Link>
            ) : (
              <p className="text-xs text-slate-400">Ask an administrator to connect an account.</p>
            )
          }
        />
      </div>
    );
  }

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!overview) return <Loading label="Loading cost data" />;

  const { spend, savings, inventory, findings, forecast } = overview;
  const changeTone = spend.change_percent > 0 ? "text-rose-600" : "text-emerald-600";
  const forecastSeries = forecast.next_months.map((point) => ({
    label: point.month,
    forecast: point.forecast,
    lower: point.lower,
  }));

  return (
    <div className="space-y-5">
      <PageHeader
        title={`Cost overview — ${overview.account.name}`}
        description="Read-only scan results, deterministic waste findings and forecasted spend for the connected account."
        actions={
          <>
            <Badge tone={overview.demo_mode ? "warning" : "success"}>
              {overview.demo_mode ? "Demo data" : "Live data"}
            </Badge>
            <button className="btn-secondary" onClick={runScan} disabled={scanning || user?.role === "viewer"}>
              <RefreshCw className={`h-4 w-4 ${scanning ? "animate-spin" : ""}`} />
              {scanning ? "Scanning…" : "Run scan"}
            </button>
          </>
        }
      />

      {scanNote ? (
        <div className="rounded-lg border border-brand-200 bg-brand-50 px-3 py-2 text-xs text-brand-800">{scanNote}</div>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Month to date"
          value={currency(spend.month_to_date)}
          hint={
            <span className={`inline-flex items-center gap-1 ${changeTone}`}>
              {spend.change_percent > 0 ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
              {percent(spend.change_percent)} vs same days last month ({currency(spend.previous_month, 0)})
            </span>
          }
          icon={Wallet}
          tone="brand"
        />
        <StatCard
          label="Monthly waste found"
          value={currency(savings.open_monthly_waste)}
          hint={`${savings.open_findings} open findings across ${inventory.ec2 + inventory.ebs} resources`}
          icon={AlertTriangle}
          tone="rose"
        />
        <StatCard
          label="Awaiting approval"
          value={currency(savings.pending_monthly_savings)}
          hint="Administrator decision required before anything runs"
          icon={Coins}
          tone="amber"
        />
        <StatCard
          label="Savings realized"
          value={currency(savings.realized_monthly_savings)}
          hint={`${currency(savings.annual_projection)} annualized from executed actions`}
          icon={CheckCircle2}
          tone="emerald"
        />
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <div className="card p-5 xl:col-span-2">
          <div className="mb-4 flex items-start justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-800">Daily spend</h2>
              <p className="text-xs text-slate-500">Last 60 days, all services. Weekends are lower by design.</p>
            </div>
            <Badge tone="neutral">{overview.account.region}</Badge>
          </div>
          <ResponsiveContainer width="100%" height={250}>
            <AreaChart data={spend.series} margin={{ top: 4, right: 8, left: -12, bottom: 0 }}>
              <defs>
                <linearGradient id="spendFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#4f46e5" stopOpacity={0.28} />
                  <stop offset="100%" stopColor="#4f46e5" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
              <XAxis
                dataKey="date"
                tickFormatter={(value: string) =>
                  new Date(value).toLocaleDateString("en-US", { month: "short", day: "numeric" })
                }
                tick={{ fontSize: 11, fill: "#94a3b8" }}
                tickLine={false}
                axisLine={false}
                minTickGap={30}
              />
              <YAxis tickFormatter={(value: number) => compactCurrency(value)} tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} width={54} />
              <Tooltip
                formatter={(value) => [currency(Number(value), 2), "Spend"]}
                labelFormatter={(label) => new Date(String(label)).toDateString()}
                contentStyle={{ borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 12 }}
              />
              <Area type="monotone" dataKey="amount" stroke="#4f46e5" strokeWidth={2} fill="url(#spendFill)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-800">Spend by service</h2>
          <p className="text-xs text-slate-500">Last 30 days</p>
          <ResponsiveContainer width="100%" height={190}>
            <PieChart>
              <Pie
                data={overview.services}
                dataKey="amount"
                nameKey="service"
                innerRadius={48}
                outerRadius={72}
                paddingAngle={2}
                stroke="none"
              >
                {overview.services.map((entry, index) => (
                  <Cell key={entry.service} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip formatter={(value) => currency(Number(value), 2)} contentStyle={{ borderRadius: 10, fontSize: 12 }} />
            </PieChart>
          </ResponsiveContainer>
          <ul className="mt-1 space-y-1.5">
            {overview.services.slice(0, 4).map((service, index) => (
              <li key={service.service} className="flex items-center justify-between gap-2 text-xs">
                <span className="flex min-w-0 items-center gap-2">
                  <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: PIE_COLORS[index % PIE_COLORS.length] }} />
                  <span className="truncate text-slate-600">{service.service.replace("Amazon ", "")}</span>
                </span>
                <span className="shrink-0 font-medium text-slate-800">{currency(service.amount)}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <div className="card p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-800">Waste by rule</h2>
            <Sparkles className="h-4 w-4 text-slate-300" />
          </div>
          {findings.by_rule.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-400">No open findings.</p>
          ) : (
            <ul className="space-y-3">
              {findings.by_rule.slice(0, 6).map((rule) => {
                const max = Math.max(...findings.by_rule.map((item) => item.waste), 1);
                return (
                  <li key={rule.rule_id}>
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="text-slate-600">{ruleLabel(rule.rule_id)}</span>
                      <span className="font-medium text-slate-800">{currency(rule.waste)}/mo</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                      <div className="h-full rounded-full bg-brand-500" style={{ width: `${(rule.waste / max) * 100}%` }} />
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
          <Link to="/recommendations" className="mt-4 inline-flex text-xs font-medium text-brand-600 hover:text-brand-700">
            View recommendations →
          </Link>
        </div>

        <div className="card p-5">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-800">Spend forecast</h2>
              <p className="text-xs text-slate-500">
                Next 12 months · {forecast.model === "none" ? "no data" : forecast.trend} · full months only
              </p>
            </div>
            <Badge tone="brand">{compactCurrency(forecast.annual_total)}/yr</Badge>
          </div>
          <ResponsiveContainer width="100%" height={170}>
            <LineChart data={forecastSeries} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
              <XAxis
                dataKey="label"
                tickFormatter={(value: string) => (value ? value.slice(5) : "")}
                tick={{ fontSize: 10, fill: "#94a3b8" }}
                tickLine={false}
                axisLine={false}
              />
              <YAxis tickFormatter={(value: number) => compactCurrency(value)} tick={{ fontSize: 10, fill: "#94a3b8" }} tickLine={false} axisLine={false} width={46} />
              <Tooltip formatter={(value) => currency(Number(value), 2)} contentStyle={{ borderRadius: 10, fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="forecast" name="Forecast" stroke="#10b981" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
          <div className="mt-2 grid grid-cols-3 gap-2 text-center">
            <div className="rounded-lg bg-slate-50 p-2">
              <p className="text-[10px] uppercase text-slate-400">Monthly avg</p>
              <p className="text-sm font-semibold text-slate-800">{currency(forecast.monthly_average)}</p>
            </div>
            <div className="rounded-lg bg-slate-50 p-2">
              <p className="text-[10px] uppercase text-slate-400">Trend</p>
              <p className="flex items-center justify-center gap-1 text-sm font-semibold capitalize text-slate-800">
                {forecast.trend === "rising" ? <TrendingDown className="h-3 w-3 rotate-180" /> : null}
                {forecast.trend}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 p-2">
              <p className="text-[10px] uppercase text-slate-400">Regions</p>
              <p className="text-sm font-semibold text-slate-800">{inventory.regions.length}</p>
            </div>
          </div>
        </div>

        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-800">Inventory</h2>
          <p className="text-xs text-slate-500">Scan of {overview.account.name}</p>
          <dl className="mt-3 space-y-2.5 text-sm">
            <div className="flex items-center justify-between">
              <dt className="flex items-center gap-2 text-slate-500">
                <Server className="h-3.5 w-3.5" /> EC2 instances
              </dt>
              <dd className="font-semibold text-slate-800">{inventory.ec2}</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="flex items-center gap-2 text-slate-500">
                <HardDrive className="h-3.5 w-3.5" /> EBS volumes
              </dt>
              <dd className="font-semibold text-slate-800">{inventory.ebs}</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-500">Unattached volumes</dt>
              <dd className="font-semibold text-amber-600">{inventory.unattached_volumes}</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-500">Idle / stopped</dt>
              <dd className="font-semibold text-amber-600">{inventory.idle_instances}</dd>
            </div>
            <div className="flex items-center justify-between border-t border-slate-100 pt-2">
              <dt className="text-slate-500">Resource run rate</dt>
              <dd className="font-semibold text-slate-900">{currency(inventory.monthly_run_rate)}/mo</dd>
            </div>
          </dl>
          <div className="mt-3 flex flex-wrap gap-1">
            {inventory.regions.map((region) => (
              <Badge key={region} tone="neutral">
                {region}
              </Badge>
            ))}
          </div>
          <Link to="/resources" className="mt-4 inline-flex text-xs font-medium text-brand-600 hover:text-brand-700">
            Browse inventory →
          </Link>
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <InsightCard result={ai} loading={aiBusy !== null} />
          {!ai && aiBusy === null ? (
            <div className="card p-5">
              <div className="flex items-start gap-3">
                <span className="rounded-lg bg-brand-50 p-2 text-brand-600">
                  <Bot className="h-4 w-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <h2 className="text-sm font-semibold text-slate-800">AI analysis</h2>
                  <p className="mt-1 text-xs leading-relaxed text-slate-500">
                    Ask the model to summarize spending or explain the recent cost spike. It only uses the
                    numbers on this page and cannot change anything.
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button className="btn-secondary" onClick={() => explain("summary")}>
                      <Sparkles className="h-3.5 w-3.5" /> Summarize spending
                    </button>
                    <button className="btn-secondary" onClick={() => explain("spike")}>
                      <AlertTriangle className="h-3.5 w-3.5" /> Explain cost spike
                    </button>
                  </div>
                  <p className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                    Engine: <AiBadge provider={overview.ai.provider} generated={overview.ai.enabled} />
                    {overview.ai.enabled ? <span>{overview.ai.model}</span> : <span>No API key set</span>}
                  </p>
                </div>
              </div>
            </div>
          ) : null}
        </div>

        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-800">Recent activity</h2>
          {overview.recent_activity.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-400">No activity yet.</p>
          ) : (
            <ul className="mt-3 space-y-3">
              {overview.recent_activity.map((entry) => (
                <li key={entry.id} className="flex gap-2.5">
                  <span
                    className={`mt-1 h-1.5 w-1.5 shrink-0 rounded-full ${
                      entry.status === "error" ? "bg-rose-500" : "bg-emerald-500"
                    }`}
                  />
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-slate-700">{entry.action}</p>
                    <p className="truncate text-[11px] text-slate-400">
                      {entry.actor_email} · {dateTime(entry.created_at)}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          )}
          <Link to="/audit" className="mt-4 inline-flex text-xs font-medium text-brand-600 hover:text-brand-700">
            Open audit log →
          </Link>
        </div>
      </div>
    </div>
  );
}
