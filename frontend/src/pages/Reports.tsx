import { Download, FileSpreadsheet, FileText, Sparkles } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Badge, StatusBadge } from "../components/Badge";
import { ErrorState, Loading } from "../components/Feedback";
import { InsightCard } from "../components/InsightCard";
import { PageHeader } from "../components/PageHeader";
import { useAccounts } from "../context/AccountContext";
import { api, type ReportData } from "../lib/api";
import { currency, dateTime, percent, ruleLabel } from "../lib/format";
import type { AiResponse } from "../types";

export default function Reports() {
  const { account, accountId } = useAccounts();
  const [data, setData] = useState<ReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState<"csv" | "pdf" | null>(null);
  const [narrative, setNarrative] = useState<AiResponse | null>(null);
  const [aiBusy, setAiBusy] = useState(false);

  const load = useCallback(async () => {
    if (!accountId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      setData(await api.reportData(accountId));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not build the report.");
    } finally {
      setLoading(false);
    }
  }, [accountId]);

  useEffect(() => {
    void load();
  }, [load]);

  const download = async (kind: "csv" | "pdf") => {
    if (!accountId) return;
    setDownloading(kind);
    try {
      if (kind === "csv") await api.downloadCsv(accountId);
      else await api.downloadPdf(accountId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed.");
    } finally {
      setDownloading(null);
    }
  };

  const generateNarrative = async () => {
    if (!accountId) return;
    setAiBusy(true);
    try {
      const result = await api.reportNarrative(accountId);
      setNarrative({ ...result, action: "report" });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate the narrative.");
    } finally {
      setAiBusy(false);
    }
  };

  if (loading) return <Loading label="Building report" />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!account || !data) {
    return (
      <ErrorState message="Connect an AWS account before generating reports." onRetry={load} />
    );
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Reports"
        description={`Optimization report for ${account.name}. The PDF and CSV contain the same figures that are shown here.`}
        actions={
          <>
            <button className="btn-secondary" onClick={() => void download("csv")} disabled={downloading !== null}>
              <FileSpreadsheet className="h-4 w-4" />
              {downloading === "csv" ? "Preparing…" : "CSV"}
            </button>
            <button className="btn-primary" onClick={() => void download("pdf")} disabled={downloading !== null}>
              <Download className="h-4 w-4" />
              {downloading === "pdf" ? "Preparing…" : "PDF"}
            </button>
          </>
        }
      />

      <div className="card p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-slate-900">{data.account.name}</h2>
              <Badge tone={data.account.is_demo ? "warning" : "success"}>
                {data.account.is_demo ? "demo data" : "live data"}
              </Badge>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Account {data.account.account_id || "n/a"} · {data.account.region} · generated{" "}
              {dateTime(data.generated_at)}
            </p>
          </div>
          <div className="text-right text-xs text-slate-400">
            <p>Last scan {dateTime(data.account.last_scanned_at)}</p>
            <p>{data.savings.open_findings} open findings</p>
          </div>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {[
            ["Month to date", currency(data.summary.month_to_date)],
            ["Previous month", currency(data.summary.previous_month)],
            ["Change", percent(data.summary.change_percent)],
            ["Monthly waste", currency(data.summary.identified_monthly_waste)],
            ["Realized savings", currency(data.savings.realized_monthly_savings)],
          ].map(([label, value]) => (
            <div key={label} className="rounded-lg border border-slate-200 p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">{label}</p>
              <p className="mt-1 text-lg font-semibold text-slate-900">{value}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <div className="card overflow-hidden xl:col-span-2">
          <div className="border-b border-slate-200 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-800">Findings in this report</h2>
            <p className="text-xs text-slate-500">{data.findings.length} rows, sorted by monthly waste.</p>
          </div>
          <div className="max-h-[420px] overflow-auto">
            <table className="w-full text-sm">
              <thead className="table-head sticky top-0">
                <tr>
                  <th className="px-4 py-2.5">Resource</th>
                  <th className="px-4 py-2.5">Rule</th>
                  <th className="px-4 py-2.5 text-right">Savings / mo</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.findings.slice(0, 30).map((row) => (
                  <tr key={`${row.resource_id}-${row.rule}`}>
                    <td className="px-4 py-2.5">
                      <p className="text-xs font-medium text-slate-800">{row.name}</p>
                      <p className="font-mono text-[11px] text-slate-400">{row.resource_id}</p>
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="text-xs text-slate-600">{ruleLabel(row.rule)}</span>
                      <Badge tone={row.severity} className="ml-1.5">
                        {row.severity}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-right text-xs font-medium text-emerald-600">
                      {currency(row.monthly_savings)}
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={row.status} />
                    </td>
                  </tr>
                ))}
                {data.findings.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-xs text-slate-400">
                      No findings recorded.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </div>

        <div className="space-y-4">
          <div className="card p-4">
            <h2 className="text-sm font-semibold text-slate-800">Forecast</h2>
            <p className="text-xs text-slate-500">
              {data.forecast.horizon_months} months · {data.forecast.model === "none" ? "no billing data" : data.forecast.model}
            </p>
            <div className="mt-3 rounded-lg bg-brand-50 p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wide text-brand-700">12-month total</p>
              <p className="text-2xl font-semibold text-brand-900">{currency(data.forecast.annual_total)}</p>
              <p className="text-[11px] text-brand-700">
                {currency(data.forecast.monthly_average)} average · trend {data.forecast.trend}
              </p>
            </div>
            <table className="mt-3 w-full text-xs">
              <tbody className="divide-y divide-slate-100">
                {data.forecast.forecast.slice(0, 6).map((point) => (
                  <tr key={point.month}>
                    <td className="py-1.5 text-slate-500">{point.month}</td>
                    <td className="py-1.5 text-right font-medium text-slate-800">{currency(point.forecast)}</td>
                    <td className="py-1.5 text-right text-[11px] text-slate-400">{currency(point.lower)}–{currency(point.upper)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="card p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-800">Executive summary</h2>
              <FileText className="h-4 w-4 text-slate-300" />
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Generates an AI narrative from the same numbers above. The text is logged and cannot change the plan.
            </p>
            <button className="btn-secondary mt-3 w-full" onClick={generateNarrative} disabled={aiBusy}>
              <Sparkles className="h-4 w-4" /> {aiBusy ? "Writing…" : "Generate summary"}
            </button>
            <div className="mt-3">
              <InsightCard result={narrative} loading={aiBusy} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
