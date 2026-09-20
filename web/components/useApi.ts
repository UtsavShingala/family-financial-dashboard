"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";

export interface ApiState<T> {
  /** The latest data we have. While `stale` is true it belongs to the previous request. */
  data: T | null;
  error: string | null;
  /** Nothing to show yet: first load. */
  loading: boolean;
  /** A newer request is in flight; `data` is being held from the last one (dim it, don't hide it). */
  stale: boolean;
}

interface Settled<T> {
  path: string;
  data: T | null;
  error: string | null;
}

/**
 * Fetch `path` whenever it changes; `null` means "do not fetch yet".
 *
 * State is only ever set from the async callbacks. On a refetch (a filter change) the previous
 * result stays on screen, flagged `stale`, so the page never flashes empty. A 401 redirects to
 * /login.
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

  const fresh = !!settled && settled.path === path;
  return {
    data: path ? (settled?.data ?? null) : null,
    error: fresh ? settled.error : null,
    loading: !!path && !settled,
    stale: !!path && !!settled && !fresh,
  };
}
