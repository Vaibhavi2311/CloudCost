import {
  Activity,
  BarChart3,
  CheckSquare,
  Cloud,
  FileText,
  LayoutDashboard,
  LogOut,
  Server,
  Shield,
  Sparkles,
  Wallet,
} from "lucide-react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { AccountProvider, useAccounts } from "../context/AccountContext";
import { Badge } from "./Badge";
import { Loading } from "./Feedback";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, roles: ["admin", "analyst", "viewer"] },
  { to: "/resources", label: "Resources", icon: Server, roles: ["admin", "analyst", "viewer"] },
  { to: "/recommendations", label: "Recommendations", icon: Sparkles, roles: ["admin", "analyst", "viewer"] },
  { to: "/approvals", label: "Approvals", icon: CheckSquare, roles: ["admin", "analyst", "viewer"] },
  { to: "/audit", label: "Audit log", icon: Shield, roles: ["admin", "analyst"] },
  { to: "/reports", label: "Reports", icon: FileText, roles: ["admin", "analyst", "viewer"] },
  { to: "/accounts", label: "AWS accounts", icon: Cloud, roles: ["admin"] },
];

const TITLES: Record<string, string> = {
  "/": "Cost overview",
  "/resources": "Resource inventory",
  "/recommendations": "Optimization recommendations",
  "/approvals": "Approval workflow",
  "/audit": "Audit trail",
  "/reports": "Reports",
  "/accounts": "AWS accounts",
};

function Header() {
  const { user, logout } = useAuth();
  const { accounts, accountId, select, loading } = useAccounts();
  const location = useLocation();
  const initials = (user?.full_name || user?.email || "?")
    .split(" ")
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/90 px-4 py-3 backdrop-blur sm:px-6">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Cloud cost intelligence</p>
        <h2 className="text-sm font-semibold text-slate-800">{TITLES[location.pathname] || "Workspace"}</h2>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {loading ? null : accounts.length > 0 ? (
          <select
            className="input max-w-[240px] py-1.5 text-xs"
            value={accountId ?? ""}
            onChange={(event) => select(Number(event.target.value))}
            aria-label="Select AWS account"
          >
            {accounts.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name} {item.is_demo ? "(demo)" : ""}
              </option>
            ))}
          </select>
        ) : (
          <Badge tone="warning">No account connected</Badge>
        )}
        <Badge tone={user?.role === "admin" ? "brand" : "neutral"}>{user?.role}</Badge>
        <div className="flex items-center gap-2 rounded-lg border border-slate-200 py-1 pl-1 pr-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-ink-900 text-[10px] font-semibold text-white">
            {initials}
          </span>
          <span className="hidden max-w-[140px] truncate text-xs text-slate-600 sm:block">{user?.email}</span>
          <button onClick={logout} className="text-slate-400 hover:text-slate-700" title="Sign out">
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </header>
  );
}

function Sidebar() {
  const { user } = useAuth();
  return (
    <aside className="hidden w-60 shrink-0 flex-col bg-ink-900 text-slate-300 lg:flex">
      <div className="flex items-center gap-2.5 px-5 py-5">
        <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-brand-700 text-white shadow-lg shadow-brand-900/40">
          <Cloud className="h-5 w-5" />
        </span>
        <div className="leading-tight">
          <p className="text-sm font-semibold text-white">CloudCost</p>
          <p className="text-[11px] text-slate-400">Intelligence platform</p>
        </div>
      </div>

      <nav className="mt-2 flex-1 space-y-1 px-3">
        {NAV.filter((item) => !user || item.roles.includes(user.role)).map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === "/"}
            className={({ isActive }) =>
              `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition ${
                isActive
                  ? "bg-white/10 font-medium text-white shadow-inner"
                  : "text-slate-400 hover:bg-white/5 hover:text-slate-100"
              }`
            }
          >
            <item.icon className="h-4 w-4" />
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className="mx-3 mb-4 rounded-xl border border-white/10 bg-white/5 p-3">
        <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          <Activity className="h-3 w-3" /> Guard rails
        </p>
        <ul className="mt-2 space-y-1 text-[11px] leading-relaxed text-slate-400">
          <li className="flex items-center gap-1.5">
            <Wallet className="h-3 w-3" /> Read-only scanning
          </li>
          <li className="flex items-center gap-1.5">
            <BarChart3 className="h-3 w-3" /> Deterministic pricing
          </li>
          <li className="flex items-center gap-1.5">
            <Shield className="h-3 w-3" /> Admin-approved changes
          </li>
        </ul>
      </div>
    </aside>
  );
}

function MobileNav() {
  const { user } = useAuth();
  return (
    <nav className="flex gap-1 overflow-x-auto border-b border-slate-200 bg-white px-2 py-2 lg:hidden">
      {NAV.filter((item) => !user || item.roles.includes(user.role)).map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.to === "/"}
          className={({ isActive }) =>
            `flex shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
              isActive ? "bg-brand-50 text-brand-700" : "text-slate-500 hover:bg-slate-50"
            }`
          }
        >
          <item.icon className="h-3.5 w-3.5" />
          {item.label}
        </NavLink>
      ))}
    </nav>
  );
}

export function Layout() {
  return (
    <AccountProvider>
      <div className="flex min-h-screen bg-slate-50">
        <Sidebar />
        <div className="flex min-w-0 flex-1 flex-col">
          <Header />
          <MobileNav />
          <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-5 sm:px-6">
            <Outlet />
          </main>
          <footer className="border-t border-slate-200 px-4 py-3 text-[11px] text-slate-400 sm:px-6">
            AI Cloud Cost Intelligence Platform · demo data is synthetic · every destructive action needs
            administrator approval
          </footer>
        </div>
      </div>
    </AccountProvider>
  );
}

export function AuthGate({ children }: { children: React.ReactNode }) {
  const { loading } = useAuth();
  if (loading) return <Loading label="Checking session" />;
  return <>{children}</>;
}
