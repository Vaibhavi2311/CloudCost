import { Cloud, Lock, ShieldCheck, Sparkles } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../lib/api";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not sign in. Is the API running?");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden flex-col justify-between overflow-hidden bg-ink-900 p-10 text-white lg:flex">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-brand-600/20 blur-3xl" />
        <div className="absolute -bottom-32 -left-16 h-96 w-96 rounded-full bg-emerald-500/10 blur-3xl" />
        <div className="relative">
          <div className="flex items-center gap-2.5">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-brand-700 shadow-lg">
              <Cloud className="h-5 w-5" />
            </span>
            <div>
              <p className="font-semibold">CloudCost Intelligence</p>
              <p className="text-xs text-slate-400">AI cloud cost optimization</p>
            </div>
          </div>

          <h1 className="mt-16 max-w-lg text-4xl font-semibold leading-tight tracking-tight">
            Find cloud waste. Explain it. Fix it with approval.
          </h1>
          <p className="mt-4 max-w-md text-sm leading-relaxed text-slate-400">
            Read-only AWS scanning, deterministic waste rules and AI explanations. Every cleanup waits
            for an administrator and leaves an audit entry.
          </p>

          <ul className="mt-10 space-y-4 text-sm">
            {[
              { icon: ShieldCheck, title: "Approval gate", text: "No resource changes without an admin decision." },
              { icon: Sparkles, title: "Grounded AI", text: "The model explains. Rules and prices decide." },
              { icon: Lock, title: "Safe credentials", text: "Encrypted at rest, read-only IAM by default." },
            ].map((item) => (
              <li key={item.title} className="flex items-start gap-3">
                <span className="mt-0.5 rounded-lg bg-white/10 p-2">
                  <item.icon className="h-4 w-4" />
                </span>
                <span>
                  <span className="block font-medium">{item.title}</span>
                  <span className="text-slate-400">{item.text}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-[11px] text-slate-500">
          Demo mode uses synthetic AWS resources and billing data. No live account is required.
        </p>
      </div>

      <div className="flex items-center justify-center bg-slate-50 px-5 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-6 flex items-center gap-2 lg:hidden">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-ink-900 text-white">
              <Cloud className="h-5 w-5" />
            </span>
            <p className="font-semibold text-slate-900">CloudCost Intelligence</p>
          </div>

          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">Sign in</h2>
          <p className="mt-1 text-sm text-slate-500">Sign in with your account.</p>

          <form onSubmit={submit} className="mt-6 space-y-4">
            <div>
              <label className="label" htmlFor="email">
                Email
              </label>
              <input
                id="email"
                type="email"
                className="input"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                autoComplete="username"
                required
              />
            </div>
            <div>
              <label className="label" htmlFor="password">
                Password
              </label>
              <input
                id="password"
                type="password"
                className="input"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete="current-password"
                required
              />
            </div>
            {error ? (
              <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</p>
            ) : null}
            <button type="submit" className="btn-primary w-full" disabled={busy}>
              {busy ? "Signing in…" : "Sign in"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
