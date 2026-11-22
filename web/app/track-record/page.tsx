"use client";

import { useState } from "react";
import { useRuleRecords } from "@/components/RuleRecord";
import { CardSkeletons, Empty } from "@/components/States";
import { Card, PageHeader, SectionTitle, segmentBtn, segmentWrap } from "@/components/ui";
import { dateYear } from "@/lib/format";
import type { RuleScore } from "@/lib/types";

// How often each price warning of the health check was right on history, next to how often the
// same thing happened to any stock. A range on every rate, a shuffle test against chance, and the
// two halves of the period apart. Not a forecast, and not a claim to share outside the family.

const WINDOWS = [
  { v: 20, label: "1 month" },
  { v: 60, label: "3 months" },
  { v: 120, label: "6 months" },
];
const OUTCOME: Record<RuleScore["outcome"], string> = {
  trailed: "trailed the Nifty fund by 5+ points",
  fell: "fell 15%+ at some point",
  beat: "beat the Nifty fund by 5+ points",
};
const pc = (v: number | null) => (v === null ? "—" : `${Math.round(v * 100)}%`);

function RangeBar({ r }: { r: RuleScore }) {
  if (r.hit_rate === null || r.low === null || r.high === null || r.base_rate === null) return null;
  const x = (v: number) => `${Math.max(0, Math.min(100, v * 100))}%`;
  return (
    <div className="relative h-4 w-full max-w-56" aria-hidden>
      <div className="absolute inset-x-0 top-1/2 h-px bg-line" />
      <div className="absolute top-1/2 h-1.5 -translate-y-1/2 rounded bg-accent-wash" style={{ left: x(r.low), width: `calc(${x(r.high)} - ${x(r.low)})` }} />
      <div className="absolute top-0 h-4 w-0.5 bg-ink-3" style={{ left: x(r.base_rate) }} title="any stock" />
      <div className="absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-accent" style={{ left: x(r.hit_rate) }} />
    </div>
  );
}

export default function TrackRecordPage() {
  const data = useRuleRecords();
  const [w, setW] = useState(60);

  if (data === null) return <CardSkeletons count={2} />;
  if (!data.params) return <Empty title="No replay yet">Run `financial-dashboard replay` to test the warnings on history.</Empty>;
  const p = data.params;
  const withEdge = Object.entries(data.summary).filter(([, v]) => !v.verdict.startsWith("no useful") && v.verdict !== "not enough cases");
  const rows = data.rows.filter((r) => r.window === w && r.period === "all");
  const half = (rule: string, outcome: string, period: string) =>
    data.rows.find((r) => r.rule === rule && r.window === w && r.outcome === outcome && r.period === period);

  return (
    <div className="space-y-8">
      <PageHeader
        title="Track record"
        subtitle={`How often each price warning was right on ${dateYear(p.from)} to ${dateYear(p.to)}, next to how often the same thing happened to any stock. Facts about the past, not a forecast.`}
      />

      <Card className="space-y-2 p-5 text-[0.9375rem] leading-relaxed text-ink-2 sm:p-6">
        <p>
          {withEdge.length === 0 ? (
            <>
              <strong className="text-ink">In short: none of these price signs has a useful edge.</strong> When one showed, the stock did
              about what any stock did over the next months. They describe where a stock is; they do not foretell where it goes.
            </>
          ) : (
            <>
              <strong className="text-ink">
                {withEdge.length} of {Object.keys(data.summary).length} signs show an edge:
              </strong>{" "}
              {withEdge.map(([, v]) => `${v.label} (${v.verdict})`).join("; ")}. The rest did about what any stock did.
            </>
          )}
        </p>
        <p className="t-meta">
          {p.months} month-ends, the {p.universe} most traded stocks of each (delisted ones included), {p.cases.toLocaleString("en-IN")} cases.
          Each warning is checked on the prices known that evening; the outcome starts at the next day&apos;s close. The range is the wider of
          a Wilson interval and a month-clustered bootstrap; &ldquo;better than random&rdquo; means beating 95% of runs with the warnings
          shuffled among each month&apos;s stocks. An edge needs a 10% lift as well, because with this many cases even a tiny one beats
          chance.
        </p>
      </Card>

      <div className={segmentWrap} role="group" aria-label="Window">
        {WINDOWS.map((o) => (
          <button key={o.v} type="button" aria-pressed={w === o.v} onClick={() => setW(o.v)} className={segmentBtn(w === o.v)}>
            {o.label}
          </button>
        ))}
      </div>

      {(["caution", "good"] as const).map((tone) => (
        <section key={tone} className="space-y-4">
          <SectionTitle>{tone === "caution" ? "Warnings" : "Good signs"}</SectionTitle>
          <Card className="overflow-hidden">
            <ul className="divide-y divide-line">
              {rows
                .filter((r) => r.tone === tone)
                .map((r) => {
                  const early = half(r.rule, r.outcome, "2020-23");
                  const late = half(r.rule, r.outcome, "2024-26");
                  return (
                    <li key={`${r.rule}-${r.outcome}`} className="grid gap-x-6 gap-y-2 px-5 py-4 sm:px-6 md:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)] md:items-center">
                      <div>
                        <div className="font-semibold">{r.label}</div>
                        <div className="t-meta">
                          {OUTCOME[r.outcome]} · fired {r.n_flags.toLocaleString("en-IN")} times in {r.n_months} months
                        </div>
                      </div>
                      <div>
                        <div className="text-[0.9375rem] tabular-nums">
                          <strong>{pc(r.hit_rate)}</strong> <span className="text-ink-3">vs {pc(r.base_rate)} any stock</span>
                        </div>
                        <div className="t-meta">range {pc(r.low)}–{pc(r.high)}</div>
                      </div>
                      <RangeBar r={r} />
                      <div className="text-[0.8125rem]">
                        <div className={r.lift !== null && r.lift >= 1.1 && r.beats_random ? "font-semibold text-accent-ink" : "text-ink-2"}>
                          {r.lift === null ? "—" : r.lift >= 1.1 && r.beats_random ? `${Math.round((r.lift - 1) * 100)}% more often` : "no useful edge"}
                        </div>
                        <div className="t-meta">
                          2020–23 {pc(early?.hit_rate ?? null)} vs {pc(early?.base_rate ?? null)} · 2024–26 {pc(late?.hit_rate ?? null)} vs{" "}
                          {pc(late?.base_rate ?? null)}
                        </div>
                      </div>
                    </li>
                  );
                })}
            </ul>
          </Card>
        </section>
      ))}

      <p className="t-meta">
        Only price warnings can be tested so far: the accounts, the owners and your own buy prices have no history on record yet. Run on{" "}
        {data.ran_at ? dateYear(data.ran_at) : "—"} with the rules at commit {data.code_version ?? "—"}. Keep these numbers inside the family:
        a past hit rate is not a promise.
      </p>
    </div>
  );
}
