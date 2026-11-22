"use client";

import { useEffect, useRef, useState } from "react";
import { pct } from "@/lib/format";
import { niceTicks } from "@/components/ValueChart";

// "Underwater" chart: how far below its own highest point each line was, day by day. Zero is the
// top edge; a new high touches it. The holdings are the accent line with a light wash (the
// subject); the index fund is a dashed neutral reference. Both are named in the legend and the
// tooltip, so neither depends on colour alone.

export interface UnderwaterPoint {
  date: string;
  portfolio: number;
  bench: number;
}

const H = 240;
const PAD = { top: 12, right: 56, bottom: 30, left: 8 };

const fmtDay = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "2-digit" });

export function DrawdownChart({ points, benchLabel }: { points: UnderwaterPoint[]; benchLabel: string }) {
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

  if (points.length < 2) return null;

  const lo = Math.min(...points.flatMap((p) => [p.portfolio, p.bench]));
  const y0 = Math.min(-1, lo * 1.12);
  const iw = width - PAD.left - PAD.right;
  const ih = H - PAD.top - PAD.bottom;
  const last = points.length - 1;
  const x = (i: number) => PAD.left + (i * iw) / last;
  const y = (v: number) => PAD.top + (v / y0) * ih;
  const line = (key: "portfolio" | "bench") =>
    points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p[key]).toFixed(1)}`).join(" ");
  const mine = line("portfolio");
  const area = `${mine} L${x(last).toFixed(1)},${PAD.top} L${x(0).toFixed(1)},${PAD.top} Z`;
  const ticks = niceTicks(y0, 0).filter((t) => t <= 0);
  const deepest = points.reduce((m, p, i) => (p.portfolio < points[m].portfolio ? i : m), 0);
  const active = hover ?? deepest;
  const a = points[active];
  const tipLeft = Math.min(Math.max(x(active) - 90, 0), width - 180);
  const xLabels = [...new Set([0, Math.floor(last / 2), last])];

  return (
    <div ref={wrap} className="relative w-full select-none">
      <div className="mb-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm font-medium text-ink-2">
        <span className="inline-flex items-center gap-2">
          <span className="h-0.5 w-5 rounded bg-accent" aria-hidden />
          Your holdings
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="w-5 border-t-2 border-dashed border-ink-3" aria-hidden />
          {benchLabel}
        </span>
      </div>
      <div className="relative">
        <svg
          width={width}
          height={H}
          role="img"
          aria-label={`Fall from the highest point so far. Deepest for your holdings: ${pct(points[deepest].portfolio)} on ${fmtDay(points[deepest].date)}.`}
          onPointerMove={(e) => {
            const box = e.currentTarget.getBoundingClientRect();
            const rel = (e.clientX - box.left - PAD.left) / iw;
            setHover(Math.min(last, Math.max(0, Math.round(rel * last))));
          }}
          onPointerLeave={() => setHover(null)}
        >
          {ticks.map((t) => (
            <g key={t}>
              <line x1={PAD.left} x2={PAD.left + iw} y1={y(t)} y2={y(t)} stroke="var(--line)" strokeWidth="1" />
              <text x={PAD.left + iw + 8} y={y(t) + 4} fontSize="12.5" fill="var(--ink-3)" style={{ fontVariantNumeric: "tabular-nums" }}>
                {t === 0 ? "high" : `${t}%`}
              </text>
            </g>
          ))}
          {xLabels.map((i) => (
            <text key={i} x={x(i)} y={H - 6} fontSize="12.5" fill="var(--ink-3)" textAnchor={i === 0 ? "start" : i === last ? "end" : "middle"}>
              {fmtDay(points[i].date)}
            </text>
          ))}
          <path d={area} fill="var(--accent)" opacity="0.1" />
          <path d={line("bench")} fill="none" stroke="var(--ink-3)" strokeWidth="1.75" strokeDasharray="5 4" />
          <path d={mine} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" />
          {hover !== null && <line x1={x(active)} x2={x(active)} y1={PAD.top} y2={PAD.top + ih} stroke="var(--line-strong)" strokeWidth="1" />}
          <circle cx={x(active)} cy={y(a.bench)} r="3.5" fill="var(--ink-3)" stroke="var(--surface)" strokeWidth="2" />
          <circle cx={x(active)} cy={y(a.portfolio)} r="4.5" fill="var(--accent)" stroke="var(--surface)" strokeWidth="2" />
        </svg>
        {hover !== null && (
          <div
            className="pointer-events-none absolute w-[180px] rounded-xl border border-line bg-surface px-3.5 py-2.5 text-xs shadow-card"
            // away from the lines: in the empty top half when they are deep, low when they are not
            style={{ left: tipLeft, top: y(Math.min(a.portfolio, a.bench)) > H / 2 ? PAD.top + 4 : H - PAD.bottom - 84 }}
          >
            <div className="text-ink-3">{fmtDay(a.date)}</div>
            <div className="mt-1 flex justify-between gap-3">
              <span className="text-ink-2">Yours</span>
              <span className="text-sm font-bold tabular-nums">{a.portfolio === 0 ? "at a high" : pct(a.portfolio)}</span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-ink-2">Index fund</span>
              <span className="text-sm font-semibold tabular-nums">{a.bench === 0 ? "at a high" : pct(a.bench)}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
