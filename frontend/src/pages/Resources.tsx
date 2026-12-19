import { Cpu, HardDrive, Search, Server } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Badge, RiskBadge, StatusBadge } from "../components/Badge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { Modal } from "../components/Modal";
import { PageHeader } from "../components/PageHeader";
import { useAccounts } from "../context/AccountContext";
import { api } from "../lib/api";
import { actionLabel, currency, dateTime } from "../lib/format";
import type { Recommendation, Resource } from "../types";

const PAGE_SIZE = 15;

export default function Resources() {
  const { accountId, account } = useAccounts();
  const [items, setItems] = useState<Resource[]>([]);
  const [total, setTotal] = useState(0);
  const [pages, setPages] = useState(1);
  const [page, setPage] = useState(1);
  const [type, setType] = useState<"" | "ec2" | "ebs">("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Resource | null>(null);
  const [detail, setDetail] = useState<{ findings: { rule_id: string; severity: string; title: string; monthly_waste: number }[]; recommendations: Recommendation[] } | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const load = useCallback(async () => {
    if (!accountId) return;
    setLoading(true);
    try {
      const result = await api.resources({
        account_id: accountId,
        resource_type: type || undefined,
        search: query || undefined,
        page,
        page_size: PAGE_SIZE,
      });
      setItems(result.items);
      setTotal(result.total);
      setPages(result.pages);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load resources.");
    } finally {
      setLoading(false);
    }
  }, [accountId, type, query, page]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    setPage(1);
  }, [type, query, accountId]);

  const openDetail = async (resource: Resource) => {
    setSelected(resource);
    setDetail(null);
    setDetailLoading(true);
    try {
      const result = await api.resource(resource.id);
      setDetail({ findings: result.findings as never, recommendations: result.recommendations });
    } catch {
      setDetail({ findings: [], recommendations: [] });
    } finally {
      setDetailLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Resource inventory"
        description={`EC2 instances and EBS volumes discovered in ${account?.name || "the selected account"}. Utilization and monthly cost are calculated by the platform.`}
        actions={<Badge tone="brand">{total} resources</Badge>}
      />

      <div className="card p-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-lg border border-slate-200 bg-slate-50 p-0.5">
            {[
              { key: "", label: "All" },
              { key: "ec2", label: "EC2" },
              { key: "ebs", label: "EBS" },
            ].map((tab) => (
              <button
                key={tab.key}
                onClick={() => setType(tab.key as "" | "ec2" | "ebs")}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                  type === tab.key ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <form
            className="relative flex-1 sm:max-w-xs"
            onSubmit={(event) => {
              event.preventDefault();
              setQuery(search.trim());
            }}
          >
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              className="input pl-9"
              placeholder="Search name, id or region"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </form>
        </div>
      </div>

      {error ? <ErrorState message={error} onRetry={load} /> : null}

      <div className="card overflow-hidden">
        {loading ? (
          <Loading label="Loading inventory" />
        ) : items.length === 0 ? (
          <EmptyState
            title="No resources match"
            description="Change the filters, or run a scan from the dashboard to refresh the inventory."
            icon={<Server className="h-5 w-5" />}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="table-head">
                <tr>
                  <th className="px-4 py-2.5">Resource</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Region</th>
                  <th className="px-4 py-2.5">State</th>
                  <th className="px-4 py-2.5">Configuration</th>
                  <th className="px-4 py-2.5">Utilization</th>
                  <th className="px-4 py-2.5 text-right">Monthly cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((resource) => (
                  <tr
                    key={resource.id}
                    className="cursor-pointer hover:bg-slate-50/70"
                    onClick={() => void openDetail(resource)}
                  >
                    <td className="px-4 py-2.5">
                      <p className="font-medium text-slate-800">{resource.name}</p>
                      <p className="font-mono text-[11px] text-slate-400">{resource.resource_id}</p>
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge tone={resource.resource_type === "ec2" ? "brand" : "info"}>
                        {resource.resource_type.toUpperCase()}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs text-slate-500">{resource.region}</td>
                    <td className="px-4 py-2.5">
                      <Badge tone={resource.state === "running" || resource.state === "in-use" ? "success" : "neutral"}>
                        {resource.state}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-xs text-slate-600">
                      {resource.resource_type === "ec2"
                        ? resource.instance_type || "—"
                        : `${resource.size_gb?.toFixed(0)} GB ${resource.volume_type}`}
                    </td>
                    <td className="px-4 py-2.5">
                      {resource.cpu_avg !== null ? (
                        <div className="flex items-center gap-2">
                          <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-100">
                            <div
                              className={`h-full rounded-full ${resource.cpu_avg < 5 ? "bg-rose-400" : "bg-emerald-500"}`}
                              style={{ width: `${Math.min(100, resource.cpu_avg)}%` }}
                            />
                          </div>
                          <span className="text-xs text-slate-500">{resource.cpu_avg.toFixed(1)}%</span>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-400">{resource.attached ? "attached" : "unattached"}</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-right font-medium text-slate-800">
                      {currency(resource.monthly_cost, 2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {pages > 1 ? (
        <div className="flex items-center justify-between text-xs text-slate-500">
          <span>
            Page {page} of {pages} · {total} resources
          </span>
          <div className="flex gap-2">
            <button className="btn-secondary" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>
              Previous
            </button>
            <button className="btn-secondary" disabled={page >= pages} onClick={() => setPage((value) => value + 1)}>
              Next
            </button>
          </div>
        </div>
      ) : null}

      <Modal
        open={selected !== null}
        onClose={() => setSelected(null)}
        title={selected?.name || "Resource"}
        description={selected ? `${selected.resource_id} · ${selected.region}` : undefined}
        width="max-w-2xl"
      >
        {selected ? (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                ["Type", selected.resource_type.toUpperCase()],
                ["State", selected.state],
                [
                  "Configuration",
                  selected.resource_type === "ec2"
                    ? selected.instance_type || "—"
                    : `${selected.size_gb?.toFixed(0)} GB ${selected.volume_type}`,
                ],
                ["Monthly cost", currency(selected.monthly_cost, 2)],
                ["Average CPU", selected.cpu_avg !== null ? `${selected.cpu_avg.toFixed(1)}%` : "—"],
                ["P95 CPU", selected.cpu_p95 !== null ? `${selected.cpu_p95.toFixed(1)}%` : "—"],
                ["Age", `${selected.age_days} days`],
                ["Network", selected.network_gb !== null ? `${selected.network_gb.toFixed(1)} GB` : "—"],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg bg-slate-50 p-2.5">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">{label}</p>
                  <p className="mt-0.5 truncate text-sm font-medium text-slate-800">{value}</p>
                </div>
              ))}
            </div>

            {Object.keys(selected.tags).length > 0 ? (
              <div>
                <p className="label">Tags</p>
                <div className="flex flex-wrap gap-1">
                  {Object.entries(selected.tags).map(([key, value]) => (
                    <Badge key={key} tone="neutral">
                      {key}={value}
                    </Badge>
                  ))}
                </div>
              </div>
            ) : null}

            <div className="rounded-lg border border-slate-200">
              <div className="border-b border-slate-100 px-3 py-2 text-xs font-semibold text-slate-700">
                Findings and recommendations
              </div>
              {detailLoading ? (
                <p className="px-3 py-4 text-xs text-slate-500">Loading…</p>
              ) : detail && detail.recommendations.length > 0 ? (
                <ul className="divide-y divide-slate-100">
                  {detail.recommendations.map((rec) => (
                    <li key={rec.id} className="px-3 py-3">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="text-sm font-medium text-slate-800">{rec.title}</p>
                          <p className="mt-0.5 text-xs text-slate-500">{rec.summary}</p>
                        </div>
                        <div className="flex shrink-0 flex-col items-end gap-1">
                          <StatusBadge status={rec.status} />
                          <span className="text-xs font-semibold text-emerald-600">
                            {currency(rec.estimated_monthly_savings)}/mo
                          </span>
                        </div>
                      </div>
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        <Badge tone="brand">{actionLabel(rec.action_type)}</Badge>
                        <RiskBadge risk={rec.risk} />
                        <Badge tone="neutral">{rec.rule_id}</Badge>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="px-3 py-4 text-xs text-slate-500">No rule matched this resource. It looks healthy.</p>
              )}
            </div>

            <p className="flex items-center gap-2 text-[11px] text-slate-400">
              <Cpu className="h-3 w-3" /> Last scanned {dateTime(selected.scanned_at)}
              <HardDrive className="ml-3 h-3 w-3" /> Data source: {selected.is_demo ? "synthetic demo" : "AWS APIs"}
            </p>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
