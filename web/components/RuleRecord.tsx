"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { RuleRecords, RuleSummary } from "@/lib/types";

// The past record of a health-check warning, under the warning itself. Fetched once per page
// and shared, so opening many holdings asks the API once.

let pending: Promise<RuleRecords | null> | null = null;
function load(): Promise<RuleRecords | null> {
  pending ??= api<RuleRecords>("/research/rules").catch(() => null);
  return pending;
}

export function useRuleRecords(): RuleRecords | null {
  const [data, setData] = useState<RuleRecords | null>(null);
  useEffect(() => {
    let live = true;
    load().then((d) => live && setData(d));
    return () => {
      live = false;
    };
  }, []);
  return data;
}

const pc = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`);

export function sentence(s: RuleSummary, points: number): string {
  const m = s.main;
  const what = s.outcome === "trailed" ? `trailed the Nifty fund by ${points}+ points` : `beat the Nifty fund by ${points}+ points`;
  return `When this showed, the stock ${what} over the next 3 months ${pc(m.hit_rate)} of the time (range ${pc(m.low)}–${pc(m.high)}), against ${pc(m.base_rate)} for any stock in the same months.`;
}

export function RuleRecordNote({ code }: { code: string }) {
  const data = useRuleRecords();
  const s = data?.summary[code];
  if (!data?.params || !s) return null;
  const none = s.verdict.startsWith("no useful");
  return (
    <p className="mt-0.5 text-[0.8125rem] leading-snug text-ink-3">
      Past record {data.params.from.slice(0, 4)}–{data.params.to.slice(0, 4)}: {sentence(s, data.params.trail_points)}{" "}
      <Link href="/track-record" className={`font-semibold hover:underline ${none ? "text-ink-2" : "text-accent-ink"}`}>
        {none ? "No useful edge: it describes the stock, it does not foretell it." : `${s.verdict[0].toUpperCase()}${s.verdict.slice(1)}.`}
      </Link>
    </p>
  );
}
