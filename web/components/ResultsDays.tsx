"use client";

import { useState } from "react";
import { dateYear, pct } from "@/lib/format";
import type { Reaction, ReactionSummary } from "@/lib/types";

// Every past results day of one stock as a dot, placed by how far it moved against the Nifty fund
// that day; the band is the likely range for the next results at today's swing size. Position
// carries the sign (left of zero = fell behind the market), colour only repeats it.

const LANE_GAP = 2.6; // % of the width two dots in one lane must keep apart
const LANES = 4;

function lanes(xs: number[]): number[] {
  const last: number[] = [];
  return xs.map((x) => {
    let k = last.findIndex((v) => x - v >= LANE_GAP);
    if (k === -1) k = last.length < LANES ? last.length : last.indexOf(Math.min(...last));
    last[k] = x;
    return k;
  });
}

export function ReactionStrip({ reactions, summary }: { reactions: Reaction[]; summary: ReactionSummary | null }) {
  const [hover, setHover] = useState<number | null>(null);
  if (reactions.length === 0) return null;
  const range = summary?.range;
  const extent = Math.max(
    2,
    ...reactions.map((r) => Math.abs(r.excess_pct)),
    ...(range ? [Math.abs(range.low_pct), Math.abs(range.high_pct)] : []),
  );
  const span = Math.ceil(extent / 2) * 2; // symmetric, in whole 2% steps
  const x = (v: number) => ((v + span) / (2 * span)) * 100;
  const order = reactions.map((r, k) => ({ r, k, x: x(r.excess_pct) })).sort((a, b) => a.x - b.x);
  const lane = lanes(order.map((o) => o.x));
  const shown = reactions[hover ?? 0]; // newest first: the latest results by default

  return (
    <div>
      <div className="relative h-[4.75rem]" onMouseLeave={() => setHover(null)}>
        {range && (
          <div
            className="absolute inset-y-0 rounded-md bg-accent-wash"
            style={{ left: `${x(range.low_pct)}%`, width: `${x(range.high_pct) - x(range.low_pct)}%` }}
            title={`Likely range for the next results: ${pct(range.low_pct)} to ${pct(range.high_pct)}`}
          />
        )}
        <div className="absolute inset-y-0 w-px bg-line-strong" style={{ left: "50%" }} aria-hidden />
        {order.map((o, n) => {
          const r = o.r;
          const latest = o.k === 0;
          const on = hover === o.k;
          return (
            <button
              key={r.day}
              type="button"
              onMouseEnter={() => setHover(o.k)}
              onFocus={() => setHover(o.k)}
              aria-label={`${dateYear(r.day)}: ${pct(r.excess_pct)} against the market`}
              className="absolute -translate-x-1/2 -translate-y-1/2 p-1.5"
              style={{ left: `${o.x}%`, top: `${18 + lane[n] * 14}px` }}
            >
              <span
                className={`block rounded-full ring-2 ring-surface ${r.excess_pct >= 0 ? "bg-up" : "bg-down"} ${
                  latest || on ? "h-3.5 w-3.5" : "h-2.5 w-2.5 opacity-80"
                } ${on ? "outline outline-2 outline-offset-1 outline-ink" : ""}`}
              />
            </button>
          );
        })}
      </div>
      <div className="t-meta flex justify-between tabular-nums" aria-hidden>
        <span>{pct(-span, 0)}</span>
        <span>behind the market · 0 · ahead of it</span>
        <span>{pct(span, 0)}</span>
      </div>
      {shown && (
        <p className="mt-2 text-[0.8125rem] text-ink-2" aria-live="polite">
          <strong className="text-ink">{dateYear(shown.day)}</strong>
          {hover === null && reactions.length > 1 ? " (latest)" : ""}: the stock {pct(shown.stock_pct)}, the Nifty fund{" "}
          {pct(shown.market_pct)}, so <strong className={shown.excess_pct >= 0 ? "text-up" : "text-down"}>{pct(shown.excess_pct)}</strong>{" "}
          against the market
          {shown.z !== null && ` (${Math.abs(shown.z).toFixed(1)}× a normal day)`}
          {shown.after_pct !== null && ` · next five sessions ${pct(shown.after_pct)}`}
        </p>
      )}
    </div>
  );
}

/** The sentence a family member reads first. */
export function ResultsSummaryLine({ s }: { s: ReactionSummary }) {
  return (
    <p className="text-[0.9375rem] leading-relaxed text-ink-2">
      <strong className="text-ink">
        {s.n === 1 ? "On its one results day on record" : `On its last ${s.n} results days`} it moved about ±
        {s.typical_pct.toFixed(1)}% against the market
      </strong>
      {s.times_normal !== null && `, ${s.times_normal.toFixed(1)}× a normal day`}. It beat the market {s.up} of {s.n} times.
      {s.range && (
        <>
          {" "}
          Eight times in ten the move fell inside a range that, at today&apos;s swing, is{" "}
          <strong className="text-ink">
            {pct(s.range.low_pct)} to {pct(s.range.high_pct)}
          </strong>
          .
        </>
      )}
      {!s.range && ` Too few results on record for a range (it needs six).`}
    </p>
  );
}

export function ResultsDaysPanel({ summary, reactions }: { summary: ReactionSummary | null; reactions: Reaction[] }) {
  return (
    <div className="space-y-4">
      {summary && <ResultsSummaryLine s={summary} />}
      <ReactionStrip reactions={reactions} summary={summary} />
      {summary && (
        <p className="t-meta">
          Each dot is one results day: the stock&apos;s move on the first session that could trade on the results, minus the Nifty fund&apos;s
          move that day. The band is the 10th to 90th percentile of past moves measured in this stock&apos;s normal days, times its swing
          today ({summary.normal_now_pct !== null ? `${summary.normal_now_pct.toFixed(1)}% a day` : "not known"}). It says how far, not
          which way.
          {summary.before_pct !== null && ` Median drift in the five sessions before: ${pct(summary.before_pct)};`}
          {summary.after_pct !== null && ` in the five after: ${pct(summary.after_pct)}.`}
        </p>
      )}
    </div>
  );
}
