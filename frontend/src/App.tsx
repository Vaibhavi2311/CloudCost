import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { useAuth } from "./context/AuthContext";
import Accounts from "./pages/Accounts";
import Approvals from "./pages/Approvals";
import AuditLog from "./pages/AuditLog";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import Recommendations from "./pages/Recommendations";
import Reports from "./pages/Reports";
import Resources from "./pages/Resources";

function Protected({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">
        Loading session…
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function AdminOnly({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  if (user?.role !== "admin") return <Navigate to="/" replace />;
  return <>{children}</>;
}

export default function App() {
  const { user } = useAuth();

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login />} />
      <Route
        element={
          <Protected>
            <Layout />
          </Protected>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="/resources" element={<Resources />} />
        <Route path="/recommendations" element={<Recommendations />} />
        <Route path="/approvals" element={<Approvals />} />
        <Route path="/audit" element={<AuditLog />} />
        <Route path="/reports" element={<Reports />} />
        <Route
          path="/accounts"
          element={
            <AdminOnly>
              <Accounts />
            </AdminOnly>
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
