"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Logo } from "@/components/Icons";
import { Card } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

function LoginForm() {
  const router = useRouter();
  const next = useSearchParams().get("next") || "/";
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // already signed in, or no password configured on the server: go straight through
  useEffect(() => {
    api<{ authenticated: boolean }>("/me")
      .then((me) => {
        if (me.authenticated) router.replace(next.startsWith("/") ? next : "/");
      })
      .catch(() => undefined);
  }, [next, router]);

  return (
    <div className="grid min-h-[70vh] place-items-center">
      <Card className="w-full max-w-sm p-7">
        <Logo className="h-9 w-9" />
        <h1 className="mt-4 text-xl font-semibold tracking-tight">Family Dashboard</h1>
        <p className="mt-1 text-sm text-ink-2">Enter the family password to continue.</p>
        <form
          className="mt-6 space-y-3"
          onSubmit={async (e) => {
            e.preventDefault();
            setBusy(true);
            setError(null);
            try {
              await api("/login", { method: "POST", body: JSON.stringify({ password }) });
              router.replace(next.startsWith("/") ? next : "/");
            } catch (err) {
              setError(err instanceof ApiError ? err.message : "Could not reach the server");
            } finally {
              setBusy(false);
            }
          }}
        >
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password"
            aria-label="Password"
            aria-invalid={!!error}
            autoFocus
            autoComplete="current-password"
            className="h-10 w-full rounded-lg border border-line bg-page px-3 text-sm outline-none transition-colors placeholder:text-ink-3 focus:border-accent"
          />
          {error && (
            <p role="alert" className="text-sm text-down">
              {error}
            </p>
          )}
          <button
            type="submit"
            disabled={busy || !password}
            className="h-10 w-full rounded-lg bg-accent text-sm font-medium text-on-accent transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            {busy ? "Checking…" : "Sign in"}
          </button>
        </form>
      </Card>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginForm />
    </Suspense>
  );
}
