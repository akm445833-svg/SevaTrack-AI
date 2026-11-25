import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, KeyRound, Mail } from "lucide-react";
import { InlineNotice } from "@/components/Feedback";
import { extractErrorMessage } from "@/services/api";
import { requestPasswordReset } from "@/services/authService";

interface RequestResult {
  sent: boolean;
  message: string | null;
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [result, setResult] = useState<RequestResult | null>(null);
  const [devToken, setDevToken] = useState<string | null>(null);
  const [retryAfter, setRetryAfter] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (retryAfter <= 0) return;
    const timer = window.setTimeout(() => setRetryAfter((value) => Math.max(0, value - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [retryAfter]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setResult(null);
    setDevToken(null);
    setSubmitting(true);
    try {
      const response = await requestPasswordReset(email.trim());
      setResult({
        sent: response.email_sent ?? false,
        message: response.email_message ?? null,
      });
      setDevToken(response.token ?? null);
      setRetryAfter(response.email_retry_after_seconds ?? 0);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container-page grid min-h-[calc(100vh-4rem)] items-center py-12">
      <div className="card mx-auto w-full max-w-md p-6 sm:p-8">
        <div className="flex items-center gap-2.5">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-700 text-white">
            <KeyRound className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-lg font-bold text-slate-900">Reset your password</h1>
            <p className="text-xs text-slate-500">We will generate a single-use reset link</p>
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

        {result ? (
          <div className="mt-5 space-y-4">
            {result.sent ? (
              <InlineNotice tone="success">
                Check your inbox for the reset link, then return to this site.
              </InlineNotice>
            ) : (
              <InlineNotice tone="warning">
                {result.message ?? "No password reset email was sent."}
              </InlineNotice>
            )}
            {retryAfter > 0 ? (
              <p className="text-xs text-slate-500" role="status">
                You can request another email in {retryAfter} second{retryAfter === 1 ? "" : "s"}.
              </p>
            ) : null}
            {devToken ? (
              <InlineNotice tone="warning">
                <p className="font-semibold">Demo environment: no mail provider is configured.</p>
                <p className="mt-1">
                  The API returned the reset token directly. Continue to set a new password.
                </p>
                <Link
                  to={`/reset-password?token=${encodeURIComponent(devToken)}`}
                  className="btn-primary mt-3"
                >
                  Continue to reset
                </Link>
              </InlineNotice>
            ) : null}
          </div>
        ) : null}

        {!devToken && !result?.sent ? (
          <form className="mt-6 space-y-4" onSubmit={handleSubmit} noValidate>
            <div>
              <label htmlFor="forgot-email" className="label">
                Email address
              </label>
              <div className="relative">
                <Mail
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="forgot-email"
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
            <button
              type="submit"
              className="btn-primary w-full py-3"
              disabled={submitting || retryAfter > 0}
            >
              {submitting
                ? "Sending reset link…"
                : retryAfter > 0
                  ? `Try again in ${retryAfter}s`
                  : "Send reset link"}
              {!submitting && retryAfter <= 0 ? (
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              ) : null}
            </button>
          </form>
        ) : null}

        <p className="mt-5 text-center text-sm text-slate-600">
          Remembered it?{" "}
          <Link to="/login" className="link">
            Back to sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
