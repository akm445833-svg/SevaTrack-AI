import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircle, ArrowRight, CheckCircle2, Lock, ShieldCheck } from "lucide-react";
import { extractErrorMessage } from "@/services/api";
import { confirmPasswordReset } from "@/services/authService";

const PASSWORD_MIN_LENGTH = 10;

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (
      password.length < PASSWORD_MIN_LENGTH ||
      !/[a-z]/.test(password) ||
      !/[A-Z]/.test(password) ||
      !/\d/.test(password)
    ) {
      setError(
        `Password must be at least ${PASSWORD_MIN_LENGTH} characters and include upper-case, lower-case and numeric characters.`,
      );
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await confirmPasswordReset(token, password);
      setDone(true);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (!token) {
    return (
      <div className="container-page grid min-h-[calc(100vh-4rem)] items-center py-12">
        <div className="card-pad mx-auto w-full max-w-md text-center">
          <span className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-amber-50 text-amber-600">
            <AlertCircle className="h-6 w-6" aria-hidden="true" />
          </span>
          <h1 className="mt-4 text-lg font-bold text-slate-900">Reset link missing</h1>
          <p className="mt-2 text-sm text-slate-600">
            Open the link from your reset request, or generate a new one.
          </p>
          <Link to="/forgot-password" className="btn-primary mt-5">
            Request a new link
          </Link>
        </div>
      </div>
    );
  }

  if (done) {
    return (
      <div className="container-page grid min-h-[calc(100vh-4rem)] items-center py-12">
        <div className="card-pad mx-auto w-full max-w-md text-center">
          <span className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-emerald-50 text-emerald-600">
            <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
          </span>
          <h1 className="mt-4 text-lg font-bold text-slate-900">Password updated</h1>
          <p className="mt-2 text-sm text-slate-600">
            All other sessions for this account were signed out. Use your new password to continue.
          </p>
          <Link to="/login" className="btn-primary mt-5">
            Sign in
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="container-page grid min-h-[calc(100vh-4rem)] items-center py-12">
      <div className="card mx-auto w-full max-w-md p-6 sm:p-8">
        <div className="flex items-center gap-2.5">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-700 text-white">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-lg font-bold text-slate-900">Choose a new password</h1>
            <p className="text-xs text-slate-500">Reset links are single-use</p>
          </div>
        </div>

        {error ? (
          <div
            className="mt-5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700"
            role="alert"
          >
            {error}
          </div>
        ) : null}

        <form className="mt-6 space-y-4" onSubmit={handleSubmit} noValidate>
          <div>
            <label htmlFor="reset-password" className="label">
              New password
            </label>
            <div className="relative">
              <Lock
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="reset-password"
                name="password"
                type="password"
                autoComplete="new-password"
                required
                minLength={PASSWORD_MIN_LENGTH}
                className="input pl-9"
                placeholder="At least 10 characters, mixed case and a digit"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </div>
          </div>
          <div>
            <label htmlFor="reset-confirm" className="label">
              Confirm new password
            </label>
            <div className="relative">
              <Lock
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="reset-confirm"
                name="confirm"
                type="password"
                autoComplete="new-password"
                required
                className="input pl-9"
                placeholder="Repeat the new password"
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
              />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full py-3" disabled={submitting}>
            {submitting ? "Updating password…" : "Update password"}
            {!submitting ? <ArrowRight className="h-4 w-4" aria-hidden="true" /> : null}
          </button>
        </form>
      </div>
    </div>
  );
}
