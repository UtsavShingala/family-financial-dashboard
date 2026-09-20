"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";

export interface ApiState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
}

interface Settled<T> {
  path: string;
  data: T | null;
  error: string | null;
}

/**
 * Fetch `path` whenever it changes; `null` means "do not fetch yet".
 *
 * State is only ever set from the async callbacks. "Loading" is derived: we are loading whenever
 * the settled result belongs to a different path than the one asked for, which also means a
 * previous page's data is never shown under a new filter. A 401 sends the visitor to /login.
 */
export function useApi<T>(path: string | null): ApiState<T> {
  const router = useRouter();
  const pathname = usePathname();
  const [settled, setSettled] = useState<Settled<T> | null>(null);

  useEffect(() => {
    if (!path) return;
    let cancelled = false;
    api<T>(path)
      .then((data) => {
        if (!cancelled) setSettled({ path, data, error: null });
      })
      .catch((e: unknown) => {
        if (cancelled) return;
        if (e instanceof ApiError && e.status === 401) {
          router.replace(`/login?next=${encodeURIComponent(pathname)}`);
          return;
        }
        setSettled({ path, data: null, error: e instanceof Error ? e.message : "failed" });
      });
    return () => {
      cancelled = true;
    };
  }, [path, pathname, router]);

  const current = settled && settled.path === path ? settled : null;
  return {
    data: current?.data ?? null,
    error: current?.error ?? null,
    loading: !!path && !current,
  };
}
