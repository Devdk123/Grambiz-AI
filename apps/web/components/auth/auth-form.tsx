"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import {
  BrandMark,
  EyeIcon,
  EyeOffIcon,
  ShieldCheckIcon,
} from "@/components/ui/icons";
import { Badge, Button } from "@/components/ui/primitives";
import {
  createClient,
  isSupabaseBrowserConfigured,
} from "@/lib/supabase/client";

interface AuthFormProps {
  initialError?: string | null;
  nextPath?: string;
}

type AuthMode = "signin" | "signup" | "forgot";

function evaluatePasswordStrength(password: string): {
  label: string;
  score: number;
  barClass: string;
} {
  if (password.length === 0) {
    return { label: "", score: 0, barClass: "bg-slate-200" };
  }
  let score = 0;
  if (password.length >= 6) score += 1;
  if (password.length >= 10) score += 1;
  if (/[A-Z]/.test(password) && /[0-9]/.test(password)) score += 1;
  if (/[^A-Za-z0-9]/.test(password)) score += 1;

  if (score <= 1) {
    return { label: "Weak", score: 1, barClass: "bg-rose-500" };
  }
  if (score <= 2) {
    return { label: "Fair", score: 2, barClass: "bg-amber-500" };
  }
  return { label: "Strong", score: 3, barClass: "bg-emerald-600" };
}

export function AuthForm({ initialError, nextPath = "/" }: AuthFormProps) {
  const router = useRouter();
  const configured = isSupabaseBrowserConfigured();
  const safeNext =
    nextPath.startsWith("/") && !nextPath.startsWith("//") ? nextPath : "/";

  const [mode, setMode] = useState<AuthMode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [awaitingConfirmationEmail, setAwaitingConfirmationEmail] = useState<
    string | null
  >(null);
  const [error, setError] = useState<string | null>(initialError ?? null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [signedInEmail, setSignedInEmail] = useState<string | null>(null);

  useEffect(() => {
    if (!configured) {
      return;
    }
    const supabase = createClient();
    supabase.auth.getUser().then(({ data }) => {
      setSignedInEmail(data.user?.email ?? null);
    });
  }, [configured]);

  const strength = evaluatePasswordStrength(password);

  function switchMode(nextMode: AuthMode) {
    setMode(nextMode);
    setError(null);
    setInfoMessage(null);
    setAwaitingConfirmationEmail(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!configured) {
      setError(
        "Supabase public environment variables are missing in apps/web/.env.local.",
      );
      return;
    }

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !trimmedEmail.includes("@")) {
      setError("Please enter a valid email address.");
      return;
    }

    if (mode === "signup") {
      if (password.length < 6) {
        setError("Password must be at least 6 characters long.");
        return;
      }
      if (password !== confirmPassword) {
        setError("Passwords do not match. Please re-enter both fields.");
        return;
      }
    }

    setSubmitting(true);
    setError(null);
    setInfoMessage(null);

    try {
      const supabase = createClient();

      if (mode === "forgot") {
        const redirectTo = `${window.location.origin}/auth/callback?next=/auth`;
        const { error: resetError } = await supabase.auth.resetPasswordForEmail(
          trimmedEmail,
          { redirectTo },
        );
        if (resetError) {
          setError(resetError.message);
          return;
        }
        setInfoMessage(
          "If an account exists for this email, a password reset link has been sent.",
        );
        return;
      }

      if (mode === "signin") {
        const { error: signInError } = await supabase.auth.signInWithPassword({
          email: trimmedEmail,
          password,
        });
        if (signInError) {
          setError(signInError.message);
          return;
        }
        router.push(safeNext);
        router.refresh();
        return;
      }

      const redirectTo = `${window.location.origin}/auth/callback?next=${encodeURIComponent(safeNext)}`;
      const { data, error: signUpError } = await supabase.auth.signUp({
        email: trimmedEmail,
        password,
        options: { emailRedirectTo: redirectTo },
      });

      if (signUpError) {
        setError(signUpError.message);
        return;
      }

      if (data.user && data.user.identities && data.user.identities.length === 0) {
        setError(
          "An account with this email already exists. Please sign in or reset your password.",
        );
        return;
      }

      if (data.user && !data.session) {
        setAwaitingConfirmationEmail(trimmedEmail);
        setInfoMessage(
          "Account created! Check your email inbox and click the confirmation link before signing in.",
        );
      } else {
        router.push(safeNext);
        router.refresh();
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Authentication request failed.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleResendConfirmation() {
    if (!configured || !awaitingConfirmationEmail || resending) {
      return;
    }
    setResending(true);
    setError(null);
    try {
      const supabase = createClient();
      const { error: resendErr } = await supabase.auth.resend({
        type: "signup",
        email: awaitingConfirmationEmail,
      });
      if (resendErr) {
        setError(resendErr.message);
      } else {
        setInfoMessage(
          `Confirmation email re-sent to ${awaitingConfirmationEmail}.`,
        );
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to resend confirmation email.",
      );
    } finally {
      setResending(false);
    }
  }

  async function handleSignOut() {
    if (!configured) {
      return;
    }
    setSubmitting(true);
    const supabase = createClient();
    await supabase.auth.signOut();
    setSignedInEmail(null);
    setSubmitting(false);
    router.refresh();
  }

  return (
    <div className="w-full max-w-md rounded-2xl border border-slate-200/90 bg-white p-6 shadow-[var(--shadow-elevated)] dark:border-slate-800 dark:bg-slate-900 sm:p-8">
      <div className="flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-600 to-teal-700 text-white shadow-sm">
            <BrandMark className="h-5 w-5" />
          </div>
          <span className="text-base font-bold tracking-tight text-slate-900 dark:text-white">
            GramBiz AI
          </span>
        </Link>
        <Link
          href="/"
          className="text-xs font-semibold text-emerald-700 hover:underline dark:text-emerald-400"
        >
          ← Back to Discovery
        </Link>
      </div>

      {!configured && (
        <div className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
          Set <code>NEXT_PUBLIC_SUPABASE_URL</code> and{" "}
          <code>NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY</code> in{" "}
          <code>apps/web/.env.local</code> to enable sign-in and sign-up.
        </div>
      )}

      {signedInEmail ? (
        <div className="mt-6 space-y-5">
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 p-4 text-xs text-emerald-900 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-200">
            <div className="flex items-center gap-2 font-semibold">
              <ShieldCheckIcon className="h-4 w-4 text-emerald-600" />
              Active Verified Session
            </div>
            <p className="mt-1 text-slate-700 dark:text-slate-300">
              Signed in as <span className="font-semibold">{signedInEmail}</span>
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link href="/" className="flex-1">
              <Button className="w-full">Open Dashboard</Button>
            </Link>
            <Link href="/reports" className="flex-1">
              <Button variant="outline" className="w-full">
                Saved Reports
              </Button>
            </Link>
          </div>
          <Button
            variant="ghost"
            onClick={handleSignOut}
            disabled={submitting}
            className="w-full"
          >
            Sign Out
          </Button>
        </div>
      ) : (
        <>
          <div className="mt-6">
            <h2 className="text-xl font-bold tracking-tight text-slate-900 dark:text-white">
              {mode === "signin"
                ? "Welcome back"
                : mode === "signup"
                  ? "Create your account"
                  : "Reset your password"}
            </h2>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              {mode === "signin"
                ? "Sign in to save hyperlocal market reports and review history."
                : mode === "signup"
                  ? "Start saving hyperlocal market analyses to your private workspace."
                  : "Enter your account email and we will send a recovery link."}
            </p>
          </div>

          {mode !== "forgot" && (
            <div
              role="tablist"
              aria-label="Authentication mode"
              className="mt-5 flex rounded-xl border border-slate-200 bg-slate-100/80 p-1 dark:border-slate-800 dark:bg-slate-950"
            >
              <button
                type="button"
                role="tab"
                aria-selected={mode === "signin"}
                onClick={() => switchMode("signin")}
                className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                  mode === "signin"
                    ? "bg-white text-slate-900 shadow-xs dark:bg-slate-800 dark:text-white"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-400"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "signup"}
                onClick={() => switchMode("signup")}
                className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                  mode === "signup"
                    ? "bg-white text-slate-900 shadow-xs dark:bg-slate-800 dark:text-white"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-400"
                }`}
              >
                Create Account
              </button>
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4" noValidate>
            <div className="space-y-1.5">
              <label
                htmlFor="auth-email"
                className="block text-xs font-semibold text-slate-700 dark:text-slate-300"
              >
                Email Address
              </label>
              <input
                id="auth-email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="founder@example.com"
                className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 transition focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            {mode !== "forgot" && (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="auth-password"
                    className="block text-xs font-semibold text-slate-700 dark:text-slate-300"
                  >
                    Password
                  </label>
                  {mode === "signin" && (
                    <button
                      type="button"
                      onClick={() => switchMode("forgot")}
                      className="text-xs font-medium text-emerald-700 hover:underline dark:text-emerald-400"
                    >
                      Forgot password?
                    </button>
                  )}
                </div>
                <div className="relative">
                  <input
                    id="auth-password"
                    type={showPassword ? "text" : "password"}
                    required
                    minLength={6}
                    autoComplete={
                      mode === "signin" ? "current-password" : "new-password"
                    }
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Minimum 6 characters"
                    className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-3.5 pr-10 text-sm text-slate-900 transition focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
                  >
                    {showPassword ? <EyeOffIcon /> : <EyeIcon />}
                  </button>
                </div>

                {mode === "signup" && password.length > 0 && (
                  <div className="space-y-1 pt-1">
                    <div className="flex gap-1">
                      {[1, 2, 3].map((step) => (
                        <div
                          key={step}
                          className={`h-1.5 flex-1 rounded-full transition ${
                            strength.score >= step
                              ? strength.barClass
                              : "bg-slate-200 dark:bg-slate-800"
                          }`}
                        />
                      ))}
                    </div>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">
                      Password strength:{" "}
                      <span className="font-semibold">{strength.label}</span>{" "}
                      (use 10+ chars with numbers &amp; symbols for stronger protection)
                    </p>
                  </div>
                )}
              </div>
            )}

            {mode === "signup" && (
              <div className="space-y-1.5">
                <label
                  htmlFor="auth-confirm-password"
                  className="block text-xs font-semibold text-slate-700 dark:text-slate-300"
                >
                  Confirm Password
                </label>
                <input
                  id="auth-confirm-password"
                  type={showPassword ? "text" : "password"}
                  required
                  minLength={6}
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Re-enter your password"
                  className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 transition focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                />
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/50 dark:text-rose-300"
              >
                {error}
              </div>
            )}

            {infoMessage && (
              <div
                role="status"
                className="space-y-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/50 dark:text-emerald-300"
              >
                <p>{infoMessage}</p>
                {awaitingConfirmationEmail && (
                  <button
                    type="button"
                    onClick={handleResendConfirmation}
                    disabled={resending}
                    className="font-semibold underline hover:no-underline disabled:opacity-50"
                  >
                    {resending
                      ? "Sending..."
                      : "Resend confirmation email"}
                  </button>
                )}
              </div>
            )}

            <Button
              type="submit"
              size="lg"
              disabled={submitting || !configured}
              className="w-full"
            >
              {submitting
                ? "Please wait..."
                : mode === "signin"
                  ? "Sign In"
                  : mode === "signup"
                    ? "Create Account"
                    : "Send Reset Link"}
            </Button>

            {mode === "forgot" && (
              <button
                type="button"
                onClick={() => switchMode("signin")}
                className="w-full text-center text-xs font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              >
                ← Return to Sign In
              </button>
            )}
          </form>

          <div className="mt-6 flex items-center justify-center gap-2 border-t border-slate-200 pt-4 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
            <Badge tone="neutral">Supabase Auth · ES256 JWT</Badge>
          </div>
        </>
      )}
    </div>
  );
}
