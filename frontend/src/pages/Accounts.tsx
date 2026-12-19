import { Cloud, Lock, Plus, RefreshCw, ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";
import { Badge, StatusBadge } from "../components/Badge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { Modal } from "../components/Modal";
import { PageHeader } from "../components/PageHeader";
import { useAccounts } from "../context/AccountContext";
import { api } from "../lib/api";
import { dateTime, relativeTime, titleCase } from "../lib/format";

const IAM_POLICY = `{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": [
      "ec2:Describe*",
      "cloudwatch:GetMetricStatistics",
      "ce:GetCostAndUsage",
      "sts:AssumeRole"
    ],
    "Resource": "*"
  }]
}`;

export default function Accounts() {
  const { accounts, loading, error, reload } = useAccounts();
  const [busyId, setBusyId] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [scanResult, setScanResult] = useState<{ accountId: number; text: string } | null>(null);
  const [addOpen, setAddOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<{ id: number; name: string } | null>(null);
  const [form, setForm] = useState({
    name: "",
    aws_account_id: "",
    region: "us-east-1",
    connection_type: "demo" as "demo" | "role" | "access_key",
    role_arn: "",
    external_id: "",
    access_key_id: "",
    secret_access_key: "",
  });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const scan = async (id: number) => {
    setBusyId(id);
    setNotice(null);
    setScanResult(null);
    try {
      const result = await api.scan(id);
      setScanResult({
        accountId: id,
        text: `${result.provider} scan: ${result.ec2_scanned} EC2, ${result.ebs_scanned} EBS, ${result.findings_created} new findings, ${result.recommendations} recommendations.`,
      });
      await reload();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Scan failed.");
    } finally {
      setBusyId(null);
    }
  };

  const create = async () => {
    setSaving(true);
    setFormError(null);
    try {
      const payload: Record<string, unknown> = {
        name: form.name,
        aws_account_id: form.aws_account_id,
        region: form.region,
        connection_type: form.connection_type,
        read_only: true,
      };
      if (form.connection_type === "role") {
        payload.role_arn = form.role_arn;
        payload.external_id = form.external_id || null;
      }
      if (form.connection_type === "access_key") {
        payload.access_key_id = form.access_key_id;
        payload.secret_access_key = form.secret_access_key;
      }
      await api.createAccount(payload);
      setAddOpen(false);
      setForm({
        name: "",
        aws_account_id: "",
        region: "us-east-1",
        connection_type: "demo",
        role_arn: "",
        external_id: "",
        access_key_id: "",
        secret_access_key: "",
      });
      setNotice("Account added. Run a scan to load its resources.");
      await reload();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not add the account.");
    } finally {
      setSaving(false);
    }
  };

  const remove = async () => {
    if (!deleteTarget) return;
    setSaving(true);
    try {
      await api.deleteAccount(deleteTarget.id);
      setDeleteTarget(null);
      setNotice("Account removed with its resources, findings and activity.");
      await reload();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not remove the account.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="AWS accounts"
        description="Connect accounts with a read-only role. Secrets are encrypted at rest and never returned by the API."
        actions={
          <button className="btn-primary" onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4" /> Add account
          </button>
        }
      />

      {notice ? (
        <div className="rounded-lg border border-brand-200 bg-brand-50 px-3 py-2 text-xs text-brand-800">{notice}</div>
      ) : null}

      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {loading ? <Loading label="Loading accounts" /> : null}

      {!loading && accounts.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<Cloud className="h-5 w-5" />}
            title="No account yet"
            description="Start with a demo account to see the full workflow, then connect a real read-only role."
            action={
              <button className="btn-primary" onClick={() => setAddOpen(true)}>
                Add account
              </button>
            }
          />
        </div>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        {accounts.map((account) => (
          <article key={account.id} className="card p-5">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <span className="rounded-xl bg-brand-50 p-2.5 text-brand-600">
                  <Cloud className="h-5 w-5" />
                </span>
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">{account.name}</h3>
                  <p className="font-mono text-[11px] text-slate-400">
                    {account.aws_account_id || "no account id"} · {account.region}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <Badge tone={account.is_demo ? "warning" : "success"}>
                      {account.is_demo ? "demo / synthetic" : "live"}
                    </Badge>
                    <Badge tone="neutral">{titleCase(account.connection_type)}</Badge>
                    <StatusBadge status={account.status} />
                    {account.read_only ? (
                      <Badge tone="info">
                        <Lock className="h-3 w-3" /> read-only
                      </Badge>
                    ) : null}
                  </div>
                </div>
              </div>
              <button
                className="btn-ghost p-1.5 text-slate-400 hover:text-rose-600"
                onClick={() => setDeleteTarget({ id: account.id, name: account.name })}
                title="Remove account"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>

            <dl className="mt-4 grid grid-cols-3 gap-2 text-center text-xs">
              <div className="rounded-lg bg-slate-50 p-2">
                <dt className="text-[10px] uppercase text-slate-400">Resources</dt>
                <dd className="text-sm font-semibold text-slate-800">{account.resource_count}</dd>
              </div>
              <div className="rounded-lg bg-slate-50 p-2">
                <dt className="text-[10px] uppercase text-slate-400">Last scan</dt>
                <dd className="text-sm font-semibold text-slate-800">{relativeTime(account.last_scanned_at)}</dd>
              </div>
              <div className="rounded-lg bg-slate-50 p-2">
                <dt className="text-[10px] uppercase text-slate-400">Credentials</dt>
                <dd className="text-sm font-semibold text-slate-800">
                  {account.credential_hint ? `…${account.credential_hint}` : account.has_credentials ? "role" : "none"}
                </dd>
              </div>
            </dl>

            {account.status_message ? (
              <p className="mt-2 text-[11px] leading-relaxed text-slate-500">{account.status_message}</p>
            ) : null}

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
              <p className="text-[11px] text-slate-400">Scanned {dateTime(account.last_scanned_at)}</p>
              <button className="btn-secondary" onClick={() => void scan(account.id)} disabled={busyId === account.id}>
                <RefreshCw className={`h-4 w-4 ${busyId === account.id ? "animate-spin" : ""}`} />
                {busyId === account.id ? "Scanning…" : "Scan now"}
              </button>
            </div>

            {scanResult?.accountId === account.id ? (
              <p className="mt-2 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-2 text-[11px] text-emerald-800">
                {scanResult.text}
              </p>
            ) : null}
          </article>
        ))}
      </div>

      <div className="card p-5">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-emerald-600" />
          <h2 className="text-sm font-semibold text-slate-800">Read-only role policy</h2>
        </div>
        <p className="mt-1 text-xs text-slate-500">
          Use this policy on the scanner role. It cannot change, stop or delete anything. The platform marks
          every connection read-only, and real execution is disabled by default.
        </p>
        <pre className="mt-3 overflow-x-auto rounded-lg bg-slate-900 p-3 font-mono text-[11px] leading-relaxed text-slate-100">
          {IAM_POLICY}
        </pre>
      </div>

      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="Add AWS account"
        description="Demo mode needs no credentials. Role and key connections are validated when you first scan."
        footer={
          <>
            <button className="btn-secondary" onClick={() => setAddOpen(false)} disabled={saving}>
              Cancel
            </button>
            <button className="btn-primary" onClick={create} disabled={saving || form.name.trim().length < 2}>
              {saving ? "Saving…" : "Add account"}
            </button>
          </>
        }
      >
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label">Name</label>
              <input
                className="input"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
                placeholder="Production AWS"
              />
            </div>
            <div>
              <label className="label">AWS account id</label>
              <input
                className="input font-mono"
                value={form.aws_account_id}
                onChange={(event) => setForm({ ...form, aws_account_id: event.target.value })}
                placeholder="123456789012"
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label">Region</label>
              <select
                className="input"
                value={form.region}
                onChange={(event) => setForm({ ...form, region: event.target.value })}
              >
                {["us-east-1", "us-east-2", "us-west-2", "eu-west-1", "eu-central-1", "ap-southeast-1", "ap-northeast-1"].map(
                  (region) => (
                    <option key={region} value={region}>
                      {region}
                    </option>
                  ),
                )}
              </select>
            </div>
            <div>
              <label className="label">Connection</label>
              <select
                className="input"
                value={form.connection_type}
                onChange={(event) =>
                  setForm({ ...form, connection_type: event.target.value as typeof form.connection_type })
                }
              >
                <option value="demo">Demo (synthetic data)</option>
                <option value="role">IAM role (recommended)</option>
                <option value="access_key">Access key (encrypted)</option>
              </select>
            </div>
          </div>

          {form.connection_type === "role" ? (
            <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div>
                <label className="label">Role ARN</label>
                <input
                  className="input font-mono text-xs"
                  value={form.role_arn}
                  onChange={(event) => setForm({ ...form, role_arn: event.target.value })}
                  placeholder="arn:aws:iam::123456789012:role/CloudCostScanner"
                />
              </div>
              <div>
                <label className="label">External ID (optional)</label>
                <input
                  className="input font-mono text-xs"
                  value={form.external_id}
                  onChange={(event) => setForm({ ...form, external_id: event.target.value })}
                  placeholder="cost-intel-7f2c"
                />
              </div>
            </div>
          ) : null}

          {form.connection_type === "access_key" ? (
            <div className="space-y-3 rounded-lg border border-amber-200 bg-amber-50 p-3">
              <p className="text-[11px] text-amber-800">
                Access keys are encrypted with the platform key and never returned. Prefer an IAM role.
              </p>
              <div>
                <label className="label">Access key id</label>
                <input
                  className="input font-mono text-xs"
                  value={form.access_key_id}
                  onChange={(event) => setForm({ ...form, access_key_id: event.target.value })}
                  placeholder="AKIA…"
                />
              </div>
              <div>
                <label className="label">Secret access key</label>
                <input
                  type="password"
                  className="input font-mono text-xs"
                  value={form.secret_access_key}
                  onChange={(event) => setForm({ ...form, secret_access_key: event.target.value })}
                />
              </div>
            </div>
          ) : null}

          {form.connection_type === "demo" ? (
            <p className="rounded-lg border border-brand-200 bg-brand-50 p-2.5 text-[11px] text-brand-800">
              Demo mode creates a deterministic synthetic estate with EC2, EBS and 120 days of billing. No AWS
              call is made.
            </p>
          ) : null}

          {formError ? (
            <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">{formError}</p>
          ) : null}
        </div>
      </Modal>

      <Modal
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        title="Remove account"
        description={deleteTarget?.name}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setDeleteTarget(null)} disabled={saving}>
              Cancel
            </button>
            <button className="btn-danger" onClick={remove} disabled={saving}>
              {saving ? "Removing…" : "Remove account"}
            </button>
          </>
        }
      >
        <p className="text-sm text-slate-600">
          This removes the stored connection, its resources, findings, recommendations and audit entries from
          the platform database. No AWS resource is touched.
        </p>
      </Modal>
    </div>
  );
}
