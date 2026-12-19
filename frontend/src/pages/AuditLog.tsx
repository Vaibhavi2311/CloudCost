import { RefreshCw, ShieldCheck } from "lucide-react";
import { Fragment, useCallback, useEffect, useState } from "react";
import { Badge, StatusBadge } from "../components/Badge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { api } from "../lib/api";
import { dateTime } from "../lib/format";
import type { AuditEntry } from "../types";

const ACTIONS = ["", "auth", "account", "scan", "ai", "approval", "action", "report", "user", "system"];
const PAGE = 50;

export default function AuditLog() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [action, setAction] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [openRow, setOpenRow] = useState<number | null>(null);

  const load = useCallback(async (offset = 0) => {
    if (offset === 0) setLoading(true);
    else setLoadingMore(true);
    try {
      const result = await api.auditLogs(PAGE, offset, action || undefined);
      setEntries((current) => (offset === 0 ? result.items : [...current, ...result.items]));
      setTotal(result.total);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the audit log.");
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }, [action]);

  useEffect(() => {
    void load(0);
  }, [load]);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Audit trail"
        description="Every login, scan, AI explanation, approval and execution is appended here. Details are stored as JSON and cannot be edited from the app."
        actions={
          <>
            <select className="input py-1.5 text-xs" value={action} onChange={(event) => setAction(event.target.value)}>
              {ACTIONS.map((option) => (
                <option key={option} value={option}>
                  {option ? `${option}.*` : "All actions"}
                </option>
              ))}
            </select>
            <button className="btn-secondary" onClick={() => void load(0)}>
              <RefreshCw className="h-4 w-4" /> Refresh
            </button>
          </>
        }
      />

      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
        <Badge tone="neutral">{total} entries</Badge>
        <span className="flex items-center gap-1">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" /> Append-only trail with actor, role and source IP
        </span>
      </div>

      {error ? <ErrorState message={error} onRetry={() => void load(0)} /> : null}

      <div className="card overflow-hidden">
        {loading ? (
          <Loading label="Loading audit entries" />
        ) : entries.length === 0 ? (
          <EmptyState title="No entries" description="Actions taken in this workspace will appear here." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="table-head">
                <tr>
                  <th className="px-4 py-2.5">When</th>
                  <th className="px-4 py-2.5">Action</th>
                  <th className="px-4 py-2.5">Actor</th>
                  <th className="px-4 py-2.5">Entity</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {entries.map((entry) => (
                  <Fragment key={entry.id}>
                    <tr
                      className="cursor-pointer hover:bg-slate-50/70"
                      onClick={() => setOpenRow(openRow === entry.id ? null : entry.id)}
                    >
                      <td className="whitespace-nowrap px-4 py-2.5 text-xs text-slate-500">{dateTime(entry.created_at)}</td>
                      <td className="px-4 py-2.5">
                        <span className="font-mono text-xs font-medium text-slate-800">{entry.action}</span>
                      </td>
                      <td className="px-4 py-2.5">
                        <p className="text-xs text-slate-700">{entry.actor_email}</p>
                        <p className="text-[11px] text-slate-400">{entry.actor_role}</p>
                      </td>
                      <td className="px-4 py-2.5 text-xs text-slate-500">
                        {entry.entity_type}
                        {entry.entity_id ? <span className="font-mono"> #{entry.entity_id}</span> : null}
                      </td>
                      <td className="px-4 py-2.5">
                        <StatusBadge status={entry.status === "success" ? "resolved" : entry.status} />
                      </td>
                      <td className="px-4 py-2.5 text-[11px] text-slate-400">
                        {openRow === entry.id ? "hide" : "show"}
                      </td>
                    </tr>
                    {openRow === entry.id ? (
                      <tr className="bg-slate-50/60">
                        <td colSpan={6} className="px-4 py-3">
                          <pre className="max-h-64 overflow-auto rounded-lg border border-slate-200 bg-white p-3 text-[11px] leading-relaxed text-slate-600">
                            {JSON.stringify(entry.details, null, 2)}
                          </pre>
                          <p className="mt-1.5 text-[11px] text-slate-400">Source IP: {entry.ip_address || "unknown"}</p>
                        </td>
                      </tr>
                    ) : null}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {entries.length < total ? (
        <div className="text-center">
          <button className="btn-secondary" onClick={() => void load(entries.length)} disabled={loadingMore}>
            {loadingMore ? "Loading…" : `Load more (${total - entries.length} left)`}
          </button>
        </div>
      ) : null}
    </div>
  );
}
