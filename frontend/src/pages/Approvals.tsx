import { CheckCircle2, ClipboardCheck, PlayCircle, ShieldAlert, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { AiBadge, Badge, RiskBadge, StatusBadge } from "../components/Badge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { Modal } from "../components/Modal";
import { PageHeader } from "../components/PageHeader";
import { useAccounts } from "../context/AccountContext";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { actionLabel, currency, dateTime, titleCase } from "../lib/format";
import type { ActionRequest, ApprovalItem, Recommendation } from "../types";

type Mode = "approve" | "reject" | "execute";

export default function Approvals() {
  const { user } = useAuth();
  const { accountId } = useAccounts();
  const [queue, setQueue] = useState<ApprovalItem[]>([]);
  const [totalSavings, setTotalSavings] = useState(0);
  const [approved, setApproved] = useState<Recommendation[]>([]);
  const [history, setHistory] = useState<ActionRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [active, setActive] = useState<{ rec: Recommendation; mode: Mode } | null>(null);
  const [reason, setReason] = useState("");
  const [dryRun, setDryRun] = useState(true);
  const [confirmation, setConfirmation] = useState("");
  const [busy, setBusy] = useState(false);

  const isAdmin = user?.role === "admin";
  const isViewer = user?.role === "viewer";

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const queueResult = await api.approvals(accountId);
      setQueue(queueResult.items);
      setTotalSavings(queueResult.total_monthly_savings);
      const approvedResult = await api.recommendations(accountId, "approved");
      setApproved(approvedResult.items);
      if (!isViewer) {
        setHistory(await api.approvalHistory(20));
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the approval queue.");
    } finally {
      setLoading(false);
    }
  }, [accountId, isViewer]);

  useEffect(() => {
    void load();
  }, [load]);

  const close = () => {
    setActive(null);
    setReason("");
    setDryRun(true);
    setConfirmation("");
  };

  const submit = async () => {
    if (!active) return;
    setBusy(true);
    setNotice(null);
    try {
      if (active.mode === "approve") {
        await api.approve(active.rec.id, reason);
        setNotice(`Approved: ${active.rec.title}`);
      } else if (active.mode === "reject") {
        await api.reject(active.rec.id, reason);
        setNotice(`Rejected: ${active.rec.title}`);
      } else {
        const result = await api.execute(
          active.rec.id,
          dryRun,
          active.rec.action_type === "snapshot_and_delete" ? confirmation : undefined,
        );
        setNotice(
          result.dry_run
            ? `Dry run finished. No change was made (${result.mode}).`
            : `Execution finished in ${result.mode} mode.`,
        );
      }
      close();
      await load();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "The action failed.");
    } finally {
      setBusy(false);
    }
  };

  const deleteNeedsConfirmation =
    active?.mode === "execute" && active.rec.action_type === "snapshot_and_delete" && !dryRun;
  const canSubmit =
    active?.mode === "reject"
      ? reason.trim().length > 2
      : active?.mode === "execute" && !dryRun && deleteNeedsConfirmation
        ? confirmation === "DELETE"
        : true;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Approval workflow"
        description="Administrators decide every change. Execution re-checks the rule, the approval and the safety limits on the backend before anything happens."
        actions={<Badge tone="warning">{queue.length} pending · {currency(totalSavings)}/mo</Badge>}
      />

      {notice ? (
        <div className="rounded-lg border border-brand-200 bg-brand-50 px-3 py-2 text-xs text-brand-800">{notice}</div>
      ) : null}

      {!isAdmin ? (
        <div className="flex items-start gap-2 rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-600">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
          <span>
            You are signed in as <span className="font-medium">{user?.role}</span>. Only an administrator can
            approve, reject or execute actions. Requests are read-only for your role.
          </span>
        </div>
      ) : null}

      {error ? <ErrorState message={error} onRetry={load} /> : null}
      {loading ? <Loading label="Loading queue" /> : null}

      {!loading && queue.length === 0 ? (
        <div className="card">
          <EmptyState
            title="The queue is empty"
            description="All recommendations have a decision. New findings from the next scan will appear here."
            icon={<ClipboardCheck className="h-5 w-5" />}
          />
        </div>
      ) : null}

      {approved.length > 0 ? (
        <div className="card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-4 py-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-800">Approved, ready to execute</h2>
              <p className="text-xs text-slate-500">
                Run a dry run first. Execution re-checks the rule and the safety limits.
              </p>
            </div>
            <Badge tone="info">{approved.length} approved</Badge>
          </div>
          <ul className="divide-y divide-slate-100">
            {approved.map((rec) => (
              <li key={rec.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-slate-800">{rec.title}</p>
                  <p className="text-[11px] text-slate-400">
                    {rec.resource?.resource_id} · {actionLabel(rec.action_type)} ·{" "}
                    {currency(rec.estimated_monthly_savings)}/mo
                  </p>
                </div>
                {isAdmin ? (
                  <button className="btn-primary" onClick={() => setActive({ rec, mode: "execute" })}>
                    <PlayCircle className="h-4 w-4" /> Execute
                  </button>
                ) : (
                  <Badge tone="neutral">Awaiting administrator</Badge>
                )}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-2">
        {queue.map(({ recommendation: rec, request }) => (
          <article key={rec.id} className="card p-4">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge tone="brand">{actionLabel(rec.action_type)}</Badge>
                  <RiskBadge risk={rec.risk} />
                  <AiBadge provider={rec.ai_provider} generated={rec.ai_generated} />
                </div>
                <h3 className="mt-2 text-sm font-semibold leading-snug text-slate-900">{rec.title}</h3>
                <p className="mt-1 text-xs text-slate-500">
                  {rec.resource?.resource_id} · {rec.resource?.region} · requested by {request?.requested_by || "system"}
                </p>
              </div>
              <div className="shrink-0 text-right">
                <p className="text-lg font-semibold text-emerald-600">{currency(rec.estimated_monthly_savings)}</p>
                <p className="text-[11px] text-slate-400">per month</p>
              </div>
            </div>

            <p className="mt-3 line-clamp-2 text-xs leading-relaxed text-slate-600">{rec.explanation}</p>

            <div className="mt-3 grid grid-cols-2 gap-2 text-[11px]">
              <div className="rounded-lg bg-slate-50 p-2">
                <p className="uppercase text-slate-400">Current config</p>
                <p className="mt-0.5 truncate font-medium text-slate-700">
                  {Object.entries(rec.current_config)
                    .filter(([key]) => ["instance_type", "volume_type", "size_gb", "state"].includes(key))
                    .map(([key, value]) => `${key.replace("_", " ")}: ${String(value)}`)
                    .join(" · ") || "—"}
                </p>
              </div>
              <div className="rounded-lg bg-emerald-50/60 p-2">
                <p className="uppercase text-emerald-600">Planned action</p>
                <p className="mt-0.5 truncate font-medium text-emerald-800">
                  {JSON.stringify(rec.recommended_config).replace(/[{}"]/g, "").replace(/,/g, " · ") || actionLabel(rec.action_type)}
                </p>
              </div>
            </div>

            {isAdmin ? (
              <div className="mt-3 flex flex-wrap gap-2">
                <button className="btn-primary" onClick={() => setActive({ rec, mode: "approve" })}>
                  <CheckCircle2 className="h-4 w-4" /> Approve
                </button>
                <button className="btn-secondary" onClick={() => setActive({ rec, mode: "reject" })}>
                  <XCircle className="h-4 w-4" /> Reject
                </button>
                <span className="self-center text-[11px] text-slate-400">
                  Approve first, then execute from the approved list.
                </span>
              </div>
            ) : null}
          </article>
        ))}
      </div>

      {!isViewer ? (
        <div className="card overflow-hidden">
          <div className="border-b border-slate-200 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-800">Action history</h2>
            <p className="text-xs text-slate-500">Decisions and executions with their stored result.</p>
          </div>
          {history.length === 0 ? (
            <p className="px-4 py-6 text-center text-xs text-slate-400">No decisions yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="table-head">
                  <tr>
                    <th className="px-4 py-2.5">Recommendation</th>
                    <th className="px-4 py-2.5">Decision</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5">Mode</th>
                    <th className="px-4 py-2.5">Decided by</th>
                    <th className="px-4 py-2.5">When</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {history.map((request) => (
                    <tr key={request.id}>
                      <td className="max-w-[280px] px-4 py-2.5">
                        <p className="truncate text-xs font-medium text-slate-800">
                          {request.recommendation?.title || `Recommendation #${request.recommendation_id}`}
                        </p>
                        <p className="truncate text-[11px] text-slate-400">
                          {request.decision_reason || "No note"}
                        </p>
                      </td>
                      <td className="px-4 py-2.5 text-xs capitalize text-slate-600">{request.decision || "—"}</td>
                      <td className="px-4 py-2.5">
                        <StatusBadge status={request.status} />
                      </td>
                      <td className="px-4 py-2.5 text-xs text-slate-600">
                        {request.executed_at ? (request.dry_run ? "dry run" : (request.result.mode as string) || "real") : "—"}
                      </td>
                      <td className="px-4 py-2.5 text-xs text-slate-600">{request.decided_by || "—"}</td>
                      <td className="px-4 py-2.5 text-xs text-slate-500">
                        {dateTime(request.executed_at || request.decided_at || request.requested_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : null}

      <Modal
        open={active !== null}
        onClose={close}
        title={
          active?.mode === "approve"
            ? "Approve recommendation"
            : active?.mode === "reject"
              ? "Reject recommendation"
              : "Execute approved action"
        }
        description={active?.rec.title}
        footer={
          <>
            <button className="btn-secondary" onClick={close} disabled={busy}>
              Cancel
            </button>
            <button
              className={active?.mode === "reject" ? "btn-danger" : "btn-primary"}
              onClick={submit}
              disabled={busy || !canSubmit}
            >
              {busy
                ? "Working…"
                : active?.mode === "approve"
                  ? "Confirm approval"
                  : active?.mode === "reject"
                    ? "Confirm rejection"
                    : dryRun
                      ? "Run dry run"
                      : "Execute now"}
            </button>
          </>
        }
      >
        {active?.mode === "reject" ? (
          <div>
            <label className="label" htmlFor="reason">
              Rejection reason (required)
            </label>
            <textarea
              id="reason"
              className="input h-24 resize-none"
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              placeholder="Example: the workload is still needed by the payments team."
            />
          </div>
        ) : active?.mode === "approve" ? (
          <div className="space-y-3 text-sm text-slate-600">
            <p>
              You approve <span className="font-medium text-slate-800">{active.rec.title}</span> for{" "}
              {active.rec.resource?.resource_id}. The action becomes executable, but nothing changes until
              you run it.
            </p>
            <div>
              <label className="label" htmlFor="approve-note">
                Note (optional)
              </label>
              <textarea
                id="approve-note"
                className="input h-20 resize-none"
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                placeholder="Ticket reference or reviewer note"
              />
            </div>
          </div>
        ) : active ? (
          <div className="space-y-4">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-600">
              <p className="font-medium text-slate-800">{active.rec.title}</p>
              <p className="mt-1 text-xs">
                Action: {titleCase(active.rec.action_type)} · Savings {currency(active.rec.estimated_monthly_savings)}/mo
              </p>
              <pre className="mt-2 overflow-x-auto rounded bg-white p-2 text-[11px] text-slate-600">
                {JSON.stringify(active.rec.recommended_config, null, 2)}
              </pre>
            </div>

            <label className="flex items-start gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                className="mt-0.5 h-4 w-4 rounded border-slate-300"
                checked={dryRun}
                onChange={(event) => setDryRun(event.target.checked)}
              />
              <span>
                <span className="font-medium">Dry run</span>
                <span className="block text-xs text-slate-500">
                  Shows what would happen without changing the resource. Recommended first.
                </span>
              </span>
            </label>

            {deleteNeedsConfirmation ? (
              <div>
                <label className="label" htmlFor="confirm">
                  Type DELETE to confirm the destructive action
                </label>
                <input
                  id="confirm"
                  className="input font-mono"
                  value={confirmation}
                  onChange={(event) => setConfirmation(event.target.value)}
                  placeholder="DELETE"
                />
              </div>
            ) : null}

            {!dryRun ? (
              <p className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-800">
                {active.rec.action_type === "snapshot_and_delete"
                  ? "A final snapshot is taken first. Deletion cannot be undone from this platform."
                  : "The backend re-checks the rule and limits. Demo accounts are simulated and never call AWS."}
              </p>
            ) : null}
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
