"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { AlertTriangle } from "@/components/Icons";
import { api } from "@/lib/api";
import type { StatusResponse } from "@/lib/types";

// One request shared by the banner and the footer. Failure to load is silent on purpose: the
// pages already say when the API is down, and a status strip must never add noise of its own.
let inflight: Promise<StatusResponse | null> | null = null;
let fetchedAt = 0;

function loadStatus(): Promise<StatusResponse | null> {
  if (!inflight || Date.now() - fetchedAt > 120_000) {
    fetchedAt = Date.now();
    inflight = api<StatusResponse>("/status").catch(() => null);
  }
  return inflight;
}

export function useStatus(): StatusResponse | null {
  const pathname = usePathname();
  const [data, setData] = useState<StatusResponse | null>(null);
  useEffect(() => {
    let cancelled = false;
    loadStatus().then((s) => {
      if (!cancelled) setData(s);
    });
    return () => {
      cancelled = true;
    };
  }, [pathname]);
  return pathname === "/login" ? null : data;
}

/** Shown on every page, but only when a check has failed: the data on screen may be wrong. */
export function StatusBanner() {
  const s = useStatus();
  if (!s || s.status !== "fail") return null;
  const failed = s.findings.filter((f) => f.status === "fail");
  return (
    <div className="border-b border-line bg-warn-wash">
      <div className="frame flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5 text-sm text-warn-ink">
        <AlertTriangle className="h-4 w-4" />
        <span className="font-bold">The data may not be reliable right now.</span>
        <span className="min-w-0">{failed[0]?.detail}</span>
        <Link href="/status" className="ml-auto shrink-0 font-bold underline underline-offset-2">
          See what is wrong
        </Link>
      </div>
    </div>
  );
}

/** A quiet line at the foot of every page on phones; on wide screens the sidebar carries it. */
export function StatusFooter() {
  const s = useStatus();
  if (!s) return null;
  const words =
    s.status === "ok"
      ? `All ${s.ok} data checks passed`
      : s.status === "warn"
        ? `${s.warn} thing${s.warn === 1 ? "" : "s"} to look at`
        : `${s.fail} problem${s.fail === 1 ? "" : "s"} with the data`;
  return (
    <footer className="frame pb-8 lg:hidden">
      <Link href="/status" className="t-meta inline-flex items-center gap-2 hover:text-ink-2">
        <span
          aria-hidden
          className={`h-2 w-2 rounded-full ${s.status === "ok" ? "bg-accent" : "bg-[var(--warn-ink)]"}`}
        />
        {words} · Status
      </Link>
    </footer>
  );
}

/** The same state in words, for the sidebar and anywhere else that needs it. */
export function statusWords(s: StatusResponse): string {
  if (s.status === "ok") return "All checks passed";
  if (s.status === "warn") return `${s.warn} thing${s.warn === 1 ? "" : "s"} to look at`;
  return `${s.fail} problem${s.fail === 1 ? "" : "s"} with the data`;
}
