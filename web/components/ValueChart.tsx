"use client";

import { useEffect, useRef, useState } from "react";
import { rupees, shortDate, signedRupees } from "@/lib/format";

// Two series on one rupee axis: what the holdings were worth (the accent line, the subject) and
// what had been paid for them (a neutral dashed reference). Both are named in the legend and
// labelled in the tooltip, so neither is identified by colour alone. The gap between them is the
// profit or loss; it is not filled green or red because it changes sign along the line.

export interface ValuePoint {
  date: string;
  value: number;
  invested: number;
}

const H = 300;
const TIP_H = 112; // tallest the tooltip gets, for the flip decision only
const PAD = { top: 14, right: 72, bottom: 30, left: 8 };

export function niceTicks(min: number, max: number, count = 4): number[] {
  const span = max - min || 1;
  const raw = span / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const out: number[] = [];
  for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) out.push(Number(v.toFixed(6)));
  return out;
}

/** 1,25,000 -> "1.25 L", 2,40,00,000 -> "2.4 Cr": axis labels stay short in Indian units. */
export function shortRupees(v: number): string {
  if (v >= 1e7) return `${(v / 1e7).toFixed(v >= 1e8 ? 1 : 2).replace(/\.?0+$/, "")} Cr`;
  if (v >= 1e5) return `${(v / 1e5).toFixed(v >= 1e6 ? 1 : 2).replace(/\.?0+$/, "")} L`;
  if (v >= 1e3) return `${(v / 1e3).toFixed(0)}k`;
  return v.toFixed(0);
}

export function ValueChart({ points }: { points: ValuePoint[] }) {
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

  if (points.length < 2) {
    return (
      <p className="t-meta py-10 text-center">
        Price history is still loading. The chart appears once there are at least two sessions to draw.
      </p>
    );
  }

  const all = points.flatMap((p) => [p.value, p.invested]);
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  const padY = (hi - lo || hi * 0.02) * 0.12;
  const y0 = Math.max(0, lo - padY);
  const y1 = hi + padY;
  const iw = width - PAD.left - PAD.right;
  const ih = H - PAD.top - PAD.bottom;
  const last = points.length - 1;
  const x = (i: number) => PAD.left + (i * iw) / last;
  const y = (v: number) => PAD.top + ih - ((v - y0) * ih) / (y1 - y0);

  const path = (key: "value" | "invested", step: boolean) =>
    points
      .map((p, i) => {
        const px = x(i).toFixed(1);
        const py = y(p[key]).toFixed(1);
        if (!i) return `M${px},${py}`;
        // money put in changes only on a purchase, so it is drawn as steps, not slopes
        return step ? `H${px} V${py}` : `L${px},${py}`;
      })
      .join(" ");

  const valueLine = path("value", false);
  const area = `${valueLine} L${x(last).toFixed(1)},${PAD.top + ih} L${x(0).toFixed(1)},${PAD.top + ih} Z`;
  const ticks = niceTicks(y0, y1);
  const xLabels = [...new Set([0, Math.floor(last / 2), last])];
  const active = hover ?? last;
  const a = points[active];
  const tipLeft = Math.min(Math.max(x(active) - 95, 0), width - 190);
  // The tooltip sits just above the hovered point and follows the line. When the point is too
  // near the top for it to fit, it flips below the point instead.
  const tipY = y(a.value); // anchored to the subject line, not the reference line
  const tipAbove = tipY > TIP_H + 16;

  return (
    <div ref={wrap} className="relative w-full select-none">
      <div className="mb-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm font-medium text-ink-2">
        <span className="inline-flex items-center gap-2">
          <span className="h-0.5 w-5 rounded bg-accent" aria-hidden />
          Worth that day
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="w-5 border-t-2 border-dashed border-ink-3" aria-hidden />
          Money put in
        </span>
      </div>

      <div className="relative">
        <svg
          width={width}
          height={H}
          role="img"
          aria-label={`Portfolio value over ${points.length} sessions, from ${rupees(points[0].value)} to ${rupees(points[last].value)}`}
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
                ₹{shortRupees(t)}
              </text>
            </g>
          ))}
          {xLabels.map((i) => (
            <text key={i} x={x(i)} y={H - 6} fontSize="12.5" fill="var(--ink-3)" textAnchor={i === 0 ? "start" : i === last ? "end" : "middle"}>
              {shortDate(points[i].date)}
            </text>
          ))}
          <path d={area} fill="var(--accent)" opacity="0.08" />
          <path d={path("invested", true)} fill="none" stroke="var(--ink-3)" strokeWidth="2" strokeDasharray="5 4" />
          <path d={valueLine} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
          {hover !== null && (
            <line x1={x(active)} x2={x(active)} y1={PAD.top} y2={PAD.top + ih} stroke="var(--line-strong)" strokeWidth="1" />
          )}
          <circle cx={x(active)} cy={y(a.invested)} r="3.5" fill="var(--ink-3)" stroke="var(--surface)" strokeWidth="2" />
          <circle cx={x(active)} cy={y(a.value)} r="4.5" fill="var(--accent)" stroke="var(--surface)" strokeWidth="2" />
        </svg>

        {hover !== null && (
          <div
            className="pointer-events-none absolute w-[190px] rounded-xl border border-line bg-surface px-3.5 py-2.5 text-xs shadow-card"
            style={{
              left: tipLeft,
              top: tipAbove ? tipY - 14 : tipY + 14,
              transform: tipAbove ? "translateY(-100%)" : undefined,
            }}
          >
            <div className="text-ink-3">{shortDate(a.date)}</div>
            <div className="mt-1 flex justify-between gap-3">
              <span className="text-ink-2">Worth</span>
              <span className="text-sm font-bold tabular-nums">{rupees(a.value)}</span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-ink-2">Put in</span>
              <span className="text-sm font-semibold tabular-nums">{rupees(a.invested)}</span>
            </div>
            <div className="mt-1 flex justify-between gap-3 border-t border-line pt-1">
              <span className="text-ink-2">Difference</span>
              <span className="text-sm font-bold tabular-nums">{signedRupees(a.value - a.invested)}</span>
            </div>
          </div>
        )}
      </div>

      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-ink-3 hover:text-ink-2">Show as a table</summary>
        <div className="mt-2 max-h-64 overflow-auto rounded-lg border border-line">
          <table className="w-full text-left tabular-nums">
            <thead className="sticky top-0 bg-surface-2 text-ink-3">
              <tr>
                {["Date", "Worth", "Money put in", "Difference"].map((h) => (
                  <th key={h} className="px-4 py-2 font-semibold">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {[...points].reverse().map((p) => (
                <tr key={p.date} className="border-t border-line">
                  <td className="px-4 py-2">{shortDate(p.date)}</td>
                  <td className="px-4 py-2">{rupees(p.value)}</td>
                  <td className="px-4 py-2">{rupees(p.invested)}</td>
                  <td className="px-4 py-2">{signedRupees(p.value - p.invested)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
