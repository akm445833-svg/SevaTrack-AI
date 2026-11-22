import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Activity, AlertCircle, ArrowRight, Lock, Mail, ShieldCheck } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { extractErrorMessage } from "@/services/api";

interface LocationState {
  from?: string;
}

export function LoginPage() {
  const { login, user, isAdmin } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const from = (location.state as LocationState | null)?.from;

  if (user) {
    return (
      <div className="container-page py-16">
        <div className="card-pad mx-auto max-w-lg text-center">
          <h1 className="text-xl font-bold text-slate-900">You are already signed in</h1>
          <p className="mt-2 text-sm text-slate-600">
            Continue as {user.name} ({user.role}).
          </p>
          <Link to={isAdmin ? "/admin" : "/dashboard"} className="btn-primary mt-5">
            Go to {isAdmin ? "admin console" : "dashboard"}
          </Link>
        </div>
      </div>
    );
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const signedIn = await login({ email: email.trim(), password });
      const destination = from ?? (signedIn.role === "admin" ? "/admin" : "/dashboard");
      navigate(destination, { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container-page grid min-h-[calc(100vh-4rem)] items-center gap-12 py-12 lg:grid-cols-2">
      <div className="hidden lg:block">
        <span className="inline-flex items-center gap-2 rounded-full border border-brand-200 bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-800">
          <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
          Secure access with JWT sessions
        </span>
        <h1 className="mt-5 text-4xl font-extrabold leading-tight tracking-tight text-slate-900">
          Sign in to monitor facility reliability
        </h1>
        <p className="mt-4 max-w-md text-slate-600">
          Citizens can explore predictions. Administrators can manage facilities, operational records and
          network-wide risk monitoring.
        </p>
        <div className="mt-8 space-y-3">
          {[
            "Availability, reliability and failure-risk predictions",
            "Data quality and freshness on every response",
            "Role-based access for administrators",
          ].map((item) => (
            <p key={item} className="flex items-center gap-2 text-sm text-slate-700">
              <span className="grid h-5 w-5 place-items-center rounded-full bg-emerald-100 text-emerald-700">
                ✓
              </span>
              {item}
            </p>
          ))}
        </div>
      </div>

      <div className="card mx-auto w-full max-w-md p-6 sm:p-8">
        <div className="flex items-center gap-2.5">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-700 text-white">
            <Activity className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-lg font-bold text-slate-900">Welcome back</h2>
            <p className="text-xs text-slate-500">Sign in to SevaTrack AI</p>
          </div>
        </div>

        {error ? (
          <div className="mt-5 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700" role="alert">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            {error}
          </div>
        ) : null}

        <form className="mt-6 space-y-4" onSubmit={handleSubmit} noValidate>
          <div>
            <label htmlFor="login-email" className="label">
              Email address
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
              <input
                id="login-email"
                name="email"
                type="email"
                autoComplete="email"
                required
                className="input pl-9"
                placeholder="you@example.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </div>
          </div>
          <div>
            <label htmlFor="login-password" className="label">
              Password
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
              <input
                id="login-password"
                name="password"
                type="password"
                autoComplete="current-password"
                required
                className="input pl-9"
                placeholder="••••••••"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </div>
            <div className="mt-2 text-right">
              <Link to="/forgot-password" className="text-xs font-semibold text-brand-700 hover:text-brand-900">
                Forgot your password?
              </Link>
            </div>
          </div>
          <button type="submit" className="btn-primary w-full py-3" disabled={submitting}>
            {submitting ? "Signing in…" : "Sign in"}
            {!submitting ? <ArrowRight className="h-4 w-4" aria-hidden="true" /> : null}
          </button>
        </form>

        {import.meta.env.DEV ? (
          <div className="mt-5 rounded-xl bg-slate-50 px-4 py-3 text-xs text-slate-600">
            <p className="font-semibold text-slate-700">Demonstration administrator (local only)</p>
            <p className="mt-1">
              Email: <code className="rounded bg-white px-1 py-0.5">admin@sevatrack.ai</code> · Password:{" "}
              <code className="rounded bg-white px-1 py-0.5">Admin@12345</code>
            </p>
            <p className="mt-1 text-slate-400">
              Configure ADMIN_EMAIL / ADMIN_PASSWORD for deployed environments.
            </p>
          </div>
        ) : null}

        <p className="mt-5 text-center text-sm text-slate-600">
          New to SevaTrack AI?{" "}
          <Link to="/register" className="link">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
