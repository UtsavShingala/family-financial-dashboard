"use client";

import { useEffect, useRef, useState } from "react";
import { rupees } from "@/lib/format";
import type { FanPoint } from "@/lib/types";
import { niceTicks, shortRupees } from "@/components/ValueChart";

// The outlook fan: where today's holdings stood after each month of the simulated years. The
// wide band holds 90 of 100 simulated years, the narrow one the middle 50, the line is the middle
// year. The index fund's middle and bad-case lines are dashed references. Bands get their meaning
// from the legend and the tooltip, never from colour alone.

const H = 280;
const PAD = { top: 14, right: 72, bottom: 30, left: 8 };
const SESSIONS_PER_MONTH = 21;

export function FanChart({ fan, valueNow, horizon }: { fan: FanPoint[]; valueNow: number; horizon: number }) {
  const wrap = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(720);
  const [hover, setHover] = useState<number | null>(null);

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setWidth(Math.max(280, entry.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const start: FanPoint = { step: 0, p05: valueNow, p25: valueNow, p50: valueNow, p75: valueNow, p95: valueNow, bench_p50: valueNow, bench_p05: valueNow };
  const pts = [start, ...fan];
  const all = pts.flatMap((p) => [p.p05, p.p95, p.bench_p05]);
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  const pad = (hi - lo) * 0.08;
  const y0 = lo - pad;
  const y1 = hi + pad;
  const iw = width - PAD.left - PAD.right;
  const ih = H - PAD.top - PAD.bottom;
  const x = (step: number) => PAD.left + (step / horizon) * iw;
  const y = (v: number) => PAD.top + ih - ((v - y0) * ih) / (y1 - y0);
  const path = (key: keyof FanPoint) => pts.map((p, i) => `${i ? "L" : "M"}${x(p.step).toFixed(1)},${y(p[key]).toFixed(1)}`).join(" ");
  const band = (lowKey: keyof FanPoint, highKey: keyof FanPoint) =>
    `${pts.map((p, i) => `${i ? "L" : "M"}${x(p.step).toFixed(1)},${y(p[highKey]).toFixed(1)}`).join(" ")} ${[...pts]
      .reverse()
      .map((p) => `L${x(p.step).toFixed(1)},${y(p[lowKey]).toFixed(1)}`)
      .join(" ")} Z`;
  const ticks = niceTicks(y0, y1);
  const months = (step: number) => Math.round(step / SESSIONS_PER_MONTH);
  const active = hover ?? pts.length - 1;
  const a = pts[active];
  // beside the hovered month, on the side with more room, so it never hides the line under it
  const tipLeft = x(a.step) > width / 2 ? Math.max(0, x(a.step) - 222) : Math.min(width - 210, x(a.step) + 12);

  return (
    <div ref={wrap} className="relative w-full select-none">
      <div className="mb-3 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-sm font-medium text-ink-2">
        <span className="inline-flex items-center gap-2">
          <span className="h-3 w-5 rounded-sm bg-accent opacity-15" aria-hidden />
          90 of 100 years
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="h-3 w-5 rounded-sm bg-accent opacity-35" aria-hidden />
          Middle 50
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="h-0.5 w-5 rounded bg-accent" aria-hidden />
          Middle year
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="w-5 border-t-2 border-dashed border-ink-3" aria-hidden />
          Index fund: middle and bad case
        </span>
      </div>
      <div className="relative">
        <svg
          width={width}
          height={H}
          role="img"
          aria-label={`Simulated value of today's holdings over ${months(horizon)} months: in 90 of 100 simulated years between ${rupees(fan.at(-1)?.p05)} and ${rupees(fan.at(-1)?.p95)}.`}
          onPointerMove={(e) => {
            const box = e.currentTarget.getBoundingClientRect();
            const step = ((e.clientX - box.left - PAD.left) / iw) * horizon;
            let best = 0;
            pts.forEach((p, i) => {
              if (Math.abs(p.step - step) < Math.abs(pts[best].step - step)) best = i;
            });
            setHover(best);
          }}
          onPointerLeave={() => setHover(null)}
        >
          {ticks.map((t) => (
            <g key={t}>
              <line x1={PAD.left} x2={PAD.left + iw} y1={y(t)} y2={y(t)} stroke="var(--line)" strokeWidth="1" />
              <text x={PAD.left + iw + 8} y={y(t) + 4} fontSize="12.5" fill="var(--ink-3)" style={{ fontVariantNumeric: "tabular-nums" }}>
                ₹{shortRupees(t)}
              </text>
            </g>
          ))}
          {[0, 3, 6, 9, 12].map((m) => {
            const step = Math.min(horizon, m * SESSIONS_PER_MONTH);
            return (
              <text key={m} x={x(step)} y={H - 6} fontSize="12.5" fill="var(--ink-3)" textAnchor={m === 0 ? "start" : m === 12 ? "end" : "middle"}>
                {m === 0 ? "today" : `${m} months`}
              </text>
            );
          })}
          <line x1={PAD.left} x2={PAD.left + iw} y1={y(valueNow)} y2={y(valueNow)} stroke="var(--line-strong)" strokeWidth="1" strokeDasharray="2 3" />
          <path d={band("p05", "p95")} fill="var(--accent)" opacity="0.13" />
          <path d={band("p25", "p75")} fill="var(--accent)" opacity="0.22" />
          <path d={path("bench_p05")} fill="none" stroke="var(--ink-3)" strokeWidth="1.5" strokeDasharray="5 4" />
          <path d={path("bench_p50")} fill="none" stroke="var(--ink-3)" strokeWidth="1.5" strokeDasharray="5 4" />
          <path d={path("p50")} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" />
          {hover !== null && <line x1={x(a.step)} x2={x(a.step)} y1={PAD.top} y2={PAD.top + ih} stroke="var(--line-strong)" strokeWidth="1" />}
          <circle cx={x(a.step)} cy={y(a.p50)} r="4.5" fill="var(--accent)" stroke="var(--surface)" strokeWidth="2" />
        </svg>
        {hover !== null && (
          <div
            className="pointer-events-none absolute w-[210px] rounded-xl border border-line bg-surface px-3.5 py-2.5 text-xs shadow-card"
            style={{ left: tipLeft, top: 8 }}
          >
            <div className="text-ink-3">{a.step === 0 ? "Today" : `After ${months(a.step)} month${months(a.step) === 1 ? "" : "s"}`}</div>
            <div className="mt-1 flex justify-between gap-3">
              <span className="text-ink-2">Good (95 of 100 below)</span>
              <span className="font-semibold tabular-nums">{rupees(a.p95)}</span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-ink-2">Middle year</span>
              <span className="text-sm font-bold tabular-nums">{rupees(a.p50)}</span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-ink-2">Bad (5 of 100 below)</span>
              <span className="font-semibold tabular-nums">{rupees(a.p05)}</span>
            </div>
            <div className="mt-1 flex justify-between gap-3 border-t border-line pt-1">
              <span className="text-ink-2">Index fund, bad</span>
              <span className="font-semibold tabular-nums">{rupees(a.bench_p05)}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
