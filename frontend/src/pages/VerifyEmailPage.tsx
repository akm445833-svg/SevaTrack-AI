import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { BadgeCheck, CheckCircle2, Loader2, Mail, XCircle } from "lucide-react";
import { InlineNotice, Spinner } from "@/components/Feedback";
import { extractErrorMessage } from "@/services/api";
import { confirmEmailVerification, requestEmailVerification } from "@/services/authService";

type VerificationState = "idle" | "pending" | "checking" | "success" | "invalid" | "expired";

interface RequestResult {
  sent: boolean;
  delivery: string;
  message: string | null;
}

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const pendingSignup = searchParams.get("pending") === "1";
  const initialDelivery = searchParams.get("delivery") ?? "not_requested";
  const initialSent = searchParams.get("sent") === "1";
  const [state, setState] = useState<VerificationState>(
    token ? "checking" : pendingSignup ? "pending" : "idle",
  );
  const [stateMessage, setStateMessage] = useState<string | null>(null);
  const [email, setEmail] = useState(searchParams.get("email") ?? "");
  const [requestResult, setRequestResult] = useState<RequestResult | null>(null);
  const [devToken, setDevToken] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [retryAfter, setRetryAfter] = useState(
    Number(searchParams.get("retry") ?? 0) || 0,
  );
  const [submitting, setSubmitting] = useState(false);
  const startedRef = useRef(false);

  useEffect(() => {
    if (retryAfter <= 0) return;
    const timer = window.setTimeout(() => setRetryAfter((value) => Math.max(0, value - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [retryAfter]);

  useEffect(() => {
    if (!token || startedRef.current) return;
    startedRef.current = true;
    confirmEmailVerification(token)
      .then((response) => {
        setState("success");
        setStateMessage(response.message);
      })
      .catch((error: unknown) => {
        const message = extractErrorMessage(error);
        const expired = message.toLowerCase().includes("expired");
        setState(expired ? "expired" : "invalid");
        setStateMessage(message);
      });
  }, [token]);

  const handleRequest = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setRequestError(null);
    setRequestResult(null);
    setDevToken(null);
    setSubmitting(true);
    try {
      const response = await requestEmailVerification(email.trim());
      setRequestResult({
        sent: response.email_sent ?? false,
        delivery: response.email_delivery ?? "not_requested",
        message: response.email_message ?? null,
      });
      setDevToken(response.token ?? null);
      setRetryAfter(response.email_retry_after_seconds ?? 0);
    } catch (error) {
      setRequestError(extractErrorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  const pendingMessage = (() => {
    if (initialSent) {
      return `We sent a verification link to ${email || "your email address"}. Check your inbox and spam folder.`;
    }
    if (initialDelivery === "failed") {
      return "The verification email could not be sent. You can request a new link below.";
    }
    if (initialDelivery === "unavailable") {
      return "Email delivery is not configured on this server, so no message was sent. Contact the administrator.";
    }
    return "No verification email was sent. Request a new link below.";
  })();

  return (
    <div className="container-page grid min-h-[calc(100vh-4rem)] items-center py-12">
      <div className="card mx-auto w-full max-w-md p-6 sm:p-8">
        <div className="flex items-center gap-2.5">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-700 text-white">
            <BadgeCheck className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-lg font-bold text-slate-900">Email verification</h1>
            <p className="text-xs text-slate-500">Confirm the address on your account</p>
          </div>
        </div>

        {state === "checking" ? (
          <div className="mt-6 flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
            <Loader2 className="h-4 w-4 animate-spin text-brand-600" aria-hidden="true" />
            Verifying your email address…
          </div>
        ) : null}

        {state === "success" ? (
          <div className="mt-6 space-y-4">
            <span className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-emerald-50 text-emerald-600">
              <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
            </span>
            <h2 className="text-center text-base font-bold text-slate-900">Email verified</h2>
            <p className="text-center text-sm text-slate-600">{stateMessage}</p>
            <div className="text-center">
              <Link to="/login" className="btn-primary">
                Sign in
              </Link>
            </div>
          </div>
        ) : null}

        {state === "pending" ? (
          <div className="mt-6 space-y-3" role="status">
            <h2 className="text-center text-base font-bold text-slate-900">
              {initialSent ? "Check your inbox" : "Verification needed"}
            </h2>
            <p className="text-center text-sm text-slate-600">{pendingMessage}</p>
          </div>
        ) : null}

        {state === "invalid" || state === "expired" ? (
          <div className="mt-6 space-y-4">
            <span className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-red-50 text-red-600">
              <XCircle className="h-6 w-6" aria-hidden="true" />
            </span>
            <h2 className="text-center text-base font-bold text-slate-900">
              {state === "expired" ? "Verification link expired" : "Verification link invalid"}
            </h2>
            <p className="text-center text-sm text-slate-600">{stateMessage}</p>
            <p className="text-center text-sm text-slate-600">
              Request a fresh verification link with the form below.
            </p>
          </div>
        ) : null}

        {state !== "checking" && state !== "success" ? (
          <div className="mt-6">
            {requestResult?.sent ? (
              <InlineNotice tone="success">
                {requestResult.message ?? "Verification email sent."}
              </InlineNotice>
            ) : null}
            {requestResult && !requestResult.sent ? (
              <InlineNotice tone="warning">
                {requestResult.message ?? "No verification email was sent."}
              </InlineNotice>
            ) : null}
            {requestError ? (
              <div
                className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700"
                role="alert"
              >
                {requestError}
              </div>
            ) : null}
            {retryAfter > 0 ? (
              <p className="mt-3 text-xs text-slate-500" role="status">
                You can request another email in {retryAfter} second{retryAfter === 1 ? "" : "s"}.
              </p>
            ) : null}
            {devToken ? (
              <div className="mt-4">
                <InlineNotice tone="warning">
                  <p className="font-semibold">Demo environment: no mail provider is configured.</p>
                  <p className="mt-1">Use the returned token to confirm the address now.</p>
                  <Link
                    to={`/verify-email?token=${encodeURIComponent(devToken)}`}
                    className="btn-primary mt-3"
                  >
                    Verify now
                  </Link>
                </InlineNotice>
              </div>
            ) : null}
            {!devToken && !requestResult?.sent ? (
              <form className="mt-4 space-y-4" onSubmit={handleRequest} noValidate>
                <div>
                  <label htmlFor="verify-email" className="label">
                    Email address
                  </label>
                  <div className="relative">
                    <Mail
                      className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                      aria-hidden="true"
                    />
                    <input
                      id="verify-email"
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
                  className="btn-secondary w-full py-2.5"
                  disabled={submitting || retryAfter > 0}
                >
                  {submitting
                    ? "Sending link…"
                    : retryAfter > 0
                      ? `Try again in ${retryAfter}s`
                      : "Resend verification link"}
                </button>
              </form>
            ) : null}
          </div>
        ) : null}

        {state === "checking" ? <Spinner label="Talking to the SevaTrack API…" /> : null}

        <p className="mt-5 text-center text-sm text-slate-600">
          <Link to="/login" className="link">
            Back to sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
