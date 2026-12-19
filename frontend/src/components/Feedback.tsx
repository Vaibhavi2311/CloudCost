import { AlertTriangle, Inbox, Loader2 } from "lucide-react";
import type { ReactNode } from "react";

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-500">
      <Loader2 className="h-4 w-4 animate-spin" /> {label}…
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="card flex flex-col items-center gap-3 p-8 text-center">
      <span className="rounded-full bg-rose-50 p-2 text-rose-600">
        <AlertTriangle className="h-5 w-5" />
      </span>
      <p className="text-sm font-medium text-slate-800">{message}</p>
      {onRetry ? (
        <button className="btn-secondary" onClick={onRetry}>
          Try again
        </button>
      ) : null}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center gap-3 px-6 py-14 text-center">
      <span className="rounded-full bg-slate-100 p-3 text-slate-400">{icon || <Inbox className="h-5 w-5" />}</span>
      <div>
        <p className="text-sm font-semibold text-slate-800">{title}</p>
        <p className="mx-auto mt-1 max-w-md text-sm text-slate-500">{description}</p>
      </div>
      {action}
    </div>
  );
}
