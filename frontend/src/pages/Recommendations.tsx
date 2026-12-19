import { ChevronDown, ChevronUp, Gauge, TrendingDown } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AiBadge, Badge, RiskBadge, StatusBadge } from "../components/Badge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { useAccounts } from "../context/AccountContext";
import { api } from "../lib/api";
import { actionLabel, currency, shortDate } from "../lib/format";
import type { Recommendation } from "../types";

const FILTERS = [
  { key: "pending_approval", label: "Pending approval" },
  { key: "approved", label: "Approved" },
  { key: "executed", label: "Executed" },
  { key: "rejected", label: "Rejected" },
  { key: "", label: "All" },
];

export default function Recommendations() {
  const { accountId } = useAccounts();
  const [items, setItems] = useState<Recommendation[]>([]);
  const [totalSavings, setTotalSavings] = useState(0);
  const [status, setStatus] = useState("pending_approval");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await api.recommendations(accountId, status || undefined);
      setItems(result.items);
      setTotalSavings(result.total_monthly_savings);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load recommendations.");
    } finally {
      setLoading(false);
    }
  }, [accountId, status]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Optimization recommendations"
        description="Each recommendation comes from a rule, a price table and (optionally) an AI explanation that passed validation. Nothing runs until an administrator approves it."
        actions={
          <Badge tone="success">
            <TrendingDown className="h-3 w-3" /> {currency(totalSavings)}/mo in view
          </Badge>
        }
      />

      <div className="flex flex-wrap gap-1.5">
        {FILTERS.map((filter) => (
          <button
            key={filter.key}
            onClick={() => setStatus(filter.key)}
            className={`rounded-full border px-3 py-1.5 text-xs font-medium transition ${
              status === filter.key
                ? "border-brand-600 bg-brand-600 text-white"
                : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
            }`}
          >
            {filter.label}
          </button>
        ))}
      </div>

      {error ? <ErrorState message={error} onRetry={load} /> : null}
      {loading ? (
        <Loading label="Loading recommendations" />
      ) : items.length === 0 ? (
        <div className="card">
          <EmptyState
            title="Nothing here"
            description="No recommendations match this filter. Run a scan to refresh the findings."
            icon={<Gauge className="h-5 w-5" />}
          />
        </div>
      ) : (
        <div className="grid gap-4 xl:grid-cols-2">
          {items.map((rec) => {
            const open = expanded === rec.id;
            return (
              <article key={rec.id} className="card flex flex-col">
                <div className="flex items-start justify-between gap-3 p-4">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge tone="brand">{actionLabel(rec.action_type)}</Badge>
                      <RiskBadge risk={rec.risk} />
                      <StatusBadge status={rec.status} />
                    </div>
                    <h3 className="mt-2 text-sm font-semibold leading-snug text-slate-900">{rec.title}</h3>
                    <p className="mt-1 text-xs leading-relaxed text-slate-500">{rec.summary}</p>
                    {rec.resource ? (
                      <p className="mt-1.5 font-mono text-[11px] text-slate-400">
                        {rec.resource.resource_id} · {rec.resource.region}
                      </p>
                    ) : null}
                  </div>
                  <div className="shrink-0 text-right">
                    <p className="text-lg font-semibold text-emerald-600">
                      {currency(rec.estimated_monthly_savings)}
                      <span className="text-[11px] font-normal text-slate-400">/mo</span>
                    </p>
                    <p className="text-[11px] text-slate-400">{currency(rec.estimated_annual_savings)}/yr</p>
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2 border-t border-slate-100 px-4 py-2.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <AiBadge provider={rec.ai_provider} generated={rec.ai_generated} />
                    <Badge tone="neutral">{Math.round(rec.confidence * 100)}% confidence</Badge>
                    <span className="text-[11px] text-slate-400">{shortDate(rec.created_at)}</span>
                  </div>
                  <button
                    className="btn-ghost px-2 py-1 text-xs"
                    onClick={() => setExpanded(open ? null : rec.id)}
                    aria-expanded={open}
                  >
                    {open ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                    {open ? "Hide" : "Details"}
                  </button>
                </div>

                {open ? (
                  <div className="space-y-3 border-t border-slate-100 bg-slate-50/50 px-4 py-4 text-sm">
                    <div>
                      <p className="label">Why it is wasteful</p>
                      <p className="leading-relaxed text-slate-600">{rec.explanation}</p>
                    </div>
                    {rec.impact ? (
                      <div>
                        <p className="label">Cost impact</p>
                        <p className="text-slate-600">{rec.impact}</p>
                      </div>
                    ) : null}
                    {rec.recommended_steps.length > 0 ? (
                      <div>
                        <p className="label">Plan</p>
                        <ol className="list-inside list-decimal space-y-1 text-slate-600">
                          {rec.recommended_steps.map((step) => (
                            <li key={step}>{step}</li>
                          ))}
                        </ol>
                      </div>
                    ) : null}
                    <div className="grid grid-cols-2 gap-2 text-xs">
                      <div className="rounded-lg border border-slate-200 bg-white p-2">
                        <p className="text-[10px] uppercase text-slate-400">Current</p>
                        <pre className="mt-1 overflow-x-auto text-[11px] text-slate-600">
                          {JSON.stringify(rec.current_config, null, 1)}
                        </pre>
                      </div>
                      <div className="rounded-lg border border-emerald-200 bg-emerald-50/40 p-2">
                        <p className="text-[10px] uppercase text-emerald-600">Target</p>
                        <pre className="mt-1 overflow-x-auto text-[11px] text-emerald-800">
                          {JSON.stringify(rec.recommended_config, null, 1)}
                        </pre>
                      </div>
                    </div>
                    {rec.validation_notes.length > 0 ? (
                      <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-800">
                        <p className="font-semibold">Validation notes</p>
                        <ul className="mt-1 list-inside list-disc space-y-0.5">
                          {rec.validation_notes.map((note) => (
                            <li key={note}>{note}</li>
                          ))}
                        </ul>
                      </div>
                    ) : (
                      <p className="text-[11px] text-slate-400">
                        Validated against the resource, the price table and the allowed action list.
                      </p>
                    )}
                    {rec.status === "pending_approval" ? (
                      <Link to="/approvals" className="btn-secondary text-xs">
                        Go to approval queue
                      </Link>
                    ) : null}
                  </div>
                ) : null}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
