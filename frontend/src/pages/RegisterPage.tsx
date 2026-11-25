import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Activity, AlertCircle, ArrowRight, BadgeCheck, Lock, Mail, User } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { extractErrorMessage } from "@/services/api";
import { InlineNotice } from "@/components/Feedback";

const PASSWORD_MIN_LENGTH = 10;

export function RegisterPage() {
  const { register, user } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [verificationToken, setVerificationToken] = useState<string | null>(null);
  const [delivery, setDelivery] = useState<string>("not_requested");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (verificationToken) {
    return (
      <div className="container-page py-16">
        <div className="card-pad mx-auto max-w-lg">
          <h1 className="text-xl font-bold text-slate-900">Account created</h1>
          <p className="mt-2 text-sm text-slate-600">
            Verify your email address before signing in to your account.
          </p>
          <div className="mt-4">
            {delivery === "unavailable" ? (
              <InlineNotice tone="warning" icon={BadgeCheck}>
                <p className="font-semibold">No email was sent: mail delivery is not configured.</p>
                <p className="mt-1">
                  The API returned the one-time verification token directly for this demonstration
                  environment. Use the button below to confirm the address now.
                </p>
              </InlineNotice>
            ) : (
              <InlineNotice tone="success" icon={BadgeCheck}>
                <p className="font-semibold">Check your inbox for the verification link.</p>
              </InlineNotice>
            )}
          </div>
          <div className="mt-5 flex flex-wrap gap-3">
            <Link
              to={`/verify-email?token=${encodeURIComponent(verificationToken)}`}
              className="btn-primary"
            >
              Verify email now
            </Link>
          </div>
        </div>
      </div>
    );
  }

  if (user) {
    return (
      <div className="container-page py-16">
        <div className="card-pad mx-auto max-w-lg text-center">
          <h1 className="text-xl font-bold text-slate-900">You already have an account</h1>
          <p className="mt-2 text-sm text-slate-600">Signed in as {user.email}.</p>
          <Link to="/dashboard" className="btn-primary mt-5">
            Go to dashboard
          </Link>
        </div>
      </div>
    );
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (name.trim().length < 2) {
      setError("Please enter your name (at least 2 characters).");
      return;
    }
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
      const result = await register({ name: name.trim(), email: email.trim(), password });
      if (!result.user.email_verified) {
        if (result.verificationToken) {
          setDelivery(result.emailDelivery);
          setVerificationToken(result.verificationToken);
          return;
        }
        const params = new URLSearchParams({
          pending: "1",
          email: result.user.email,
        });
        if (result.verificationEmailSent) params.set("sent", "1");
        if (result.emailDelivery) params.set("delivery", result.emailDelivery);
        if (result.emailRetryAfterSeconds) {
          params.set("retry", String(result.emailRetryAfterSeconds));
        }
        navigate(`/verify-email?${params.toString()}`, { replace: true });
        return;
      }
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container-page grid min-h-[calc(100vh-4rem)] items-center gap-12 py-12 lg:grid-cols-2">
      <div className="hidden lg:block">
        <span className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
          Citizen access · free demonstration account
        </span>
        <h1 className="mt-5 text-4xl font-extrabold leading-tight tracking-tight text-slate-900">
          Track the public services your community depends on
        </h1>
        <p className="mt-4 max-w-md text-slate-600">
          Create an account to access the citizen dashboard, save your exploration filters and review the
          latest AI predictions for facilities across India.
        </p>
        <div className="mt-8 rounded-2xl border border-brand-100 bg-brand-50/60 p-5 text-sm text-brand-900">
          <p className="font-semibold">Account roles</p>
          <p className="mt-1.5 text-brand-800/80">
            Self-registration creates a <strong>citizen</strong> account. Administrator permissions are granted
            separately by an existing administrator.
          </p>
        </div>
      </div>

      <div className="card mx-auto w-full max-w-md p-6 sm:p-8">
        <div className="flex items-center gap-2.5">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-700 text-white">
            <Activity className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-lg font-bold text-slate-900">Create your account</h2>
            <p className="text-xs text-slate-500">Citizen access to SevaTrack AI</p>
          </div>
        </div>

        {error ? (
          <div className="mt-5 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700" role="alert">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            {error}
          </div>
        ) : null}
        {error?.toLowerCase().includes("account was created") ? (
          <Link
            to={`/verify-email?email=${encodeURIComponent(email.trim())}`}
            className="link mt-3 inline-block text-sm"
          >
            Request a new verification link
          </Link>
        ) : null}

        <form className="mt-6 space-y-4" onSubmit={handleSubmit} noValidate>
          <div>
            <label htmlFor="register-name" className="label">
              Full name
            </label>
            <div className="relative">
              <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
              <input
                id="register-name"
                name="name"
                type="text"
                autoComplete="name"
                required
                minLength={2}
                className="input pl-9"
                placeholder="Your name"
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </div>
          </div>
          <div>
            <label htmlFor="register-email" className="label">
              Email address
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
              <input
                id="register-email"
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
            <label htmlFor="register-password" className="label">
              Password
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
              <input
                id="register-password"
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
            <p className="mt-1.5 text-xs text-slate-500">
              Use at least {PASSWORD_MIN_LENGTH} characters with upper-case, lower-case and numeric
              characters.
            </p>
          </div>
          <div>
            <label htmlFor="register-confirm" className="label">
              Confirm password
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
              <input
                id="register-confirm"
                name="confirm"
                type="password"
                autoComplete="new-password"
                required
                className="input pl-9"
                placeholder="Repeat your password"
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
              />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full py-3" disabled={submitting}>
            {submitting ? "Creating account…" : "Create account"}
            {!submitting ? <ArrowRight className="h-4 w-4" aria-hidden="true" /> : null}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-slate-600">
          Already registered?{" "}
          <Link to="/login" className="link">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
