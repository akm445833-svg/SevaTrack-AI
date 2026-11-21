import { Navigate, Outlet, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Spinner } from "@/components/Feedback";

export function ProtectedRoute({ adminOnly = false }: { adminOnly?: boolean }) {
  const { user, loading, isAdmin } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="container-page py-10">
        <Spinner label="Checking your session…" />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (adminOnly && !isAdmin) {
    return (
      <div className="container-page py-10">
        <div className="card-pad mx-auto max-w-lg text-center">
          <span className="mx-auto mb-4 inline-flex rounded-full bg-amber-50 p-3 text-amber-600">
            <ShieldAlert className="h-7 w-7" aria-hidden="true" />
          </span>
          <h1 className="text-xl font-bold text-slate-900">Administrator access required</h1>
          <p className="mt-2 text-sm text-slate-600">
            Your account does not have administrator permissions. Sign in with an administrator account to
            manage facilities, records and risk monitoring.
          </p>
          <Link to="/dashboard" className="btn-primary mt-5">
            Back to dashboard
          </Link>
        </div>
      </div>
    );
  }

  return <Outlet />;
}
