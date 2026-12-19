import { Bot, ListChecks, Sparkles, TrendingUp } from "lucide-react";
import type { AiResponse } from "../types";
import { AiBadge } from "./Badge";

export function InsightCard({ result, loading }: { result: AiResponse | null; loading?: boolean }) {
  if (loading) {
    return (
      <div className="card animate-pulse space-y-3 p-5">
        <div className="h-4 w-40 rounded bg-slate-200" />
        <div className="h-3 w-full rounded bg-slate-100" />
        <div className="h-3 w-5/6 rounded bg-slate-100" />
        <div className="h-3 w-2/3 rounded bg-slate-100" />
      </div>
    );
  }
  if (!result) return null;
  return (
    <div className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-gradient-to-r from-brand-50/70 to-white px-5 py-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          <span className="rounded-lg bg-brand-600/10 p-1.5 text-brand-700">
            <Sparkles className="h-4 w-4" />
          </span>
          AI analysis
        </div>
        <div className="flex items-center gap-2">
          <AiBadge provider={result.provider} generated={result.ai_generated} />
          {result.ai_generated ? <span className="text-[11px] text-slate-400">{result.model}</span> : null}
        </div>
      </div>
      <div className="space-y-4 px-5 py-4">
        <p className="text-sm leading-relaxed text-slate-700">{result.explanation}</p>
        {result.impact ? (
          <div className="flex gap-2 rounded-lg bg-slate-50 p-3 text-sm text-slate-700">
            <TrendingUp className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
            <span>{result.impact}</span>
          </div>
        ) : null}
        {result.steps.length > 0 ? (
          <div>
            <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
              <ListChecks className="h-3.5 w-3.5" /> Suggested steps
            </p>
            <ol className="space-y-1.5 text-sm text-slate-600">
              {result.steps.map((step, index) => (
                <li key={index} className="flex gap-2">
                  <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-brand-50 text-[10px] font-semibold text-brand-700">
                    {index + 1}
                  </span>
                  {step}
                </li>
              ))}
            </ol>
          </div>
        ) : null}
        {result.validation_notes.length > 0 ? (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
            <p className="mb-1 flex items-center gap-1 font-semibold">
              <Bot className="h-3.5 w-3.5" /> Validation notes
            </p>
            <ul className="list-inside list-disc space-y-0.5">
              {result.validation_notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          </div>
        ) : null}
        <p className="border-t border-slate-100 pt-2 text-[11px] text-slate-400">
          AI only explains. Detecting waste, pricing and every cloud change stay deterministic and
          require administrator approval.
        </p>
      </div>
    </div>
  );
}
