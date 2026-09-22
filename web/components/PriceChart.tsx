"use client";

import { useEffect, useRef, useState } from "react";
import { controlClass, segmentBtn, segmentWrap } from "@/components/ui";
import { price, shortDate } from "@/lib/format";
import type { Bar } from "@/lib/types";

// Single series, so: no legend (the title names it), a 2px line with a 10% wash, solid hairline
// grid, an end dot with a surface ring, and a crosshair + tooltip. The line wears the accent,
// not green or red: direction is already stated by the delta beside the price.

const H = 300; // includes the x-axis band, so the card never scrolls
const TIP_H = 84; // tallest the tooltip gets, for the flip decision only
const PAD = { top: 14, right: 64, bottom: 30, left: 8 };

function niceTicks(min: number, max: number, count = 4): number[] {
  const span = max - min || 1;
  const raw = span / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const start = Math.ceil(min / step) * step;
  const out: number[] = [];
  for (let v = start; v <= max + 1e-9; v += step) out.push(Number(v.toFixed(6)));
  return out;
}

export function PriceChart({ bars }: { bars: Bar[] }) {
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

  const pts = bars.filter((b): b is Bar & { close: number } => b.close !== null);
  if (pts.length < 2) {
    return (
      <p className="py-10 text-center text-sm text-ink-3">
        Price history builds up one session at a time. There is not enough yet to draw.
      </p>
    );
  }

  const closes = pts.map((p) => p.close);
  const lo = Math.min(...closes);
  const hi = Math.max(...closes);
  const padY = (hi - lo || hi * 0.02) * 0.12;
  const y0 = lo - padY;
  const y1 = hi + padY;
  const iw = width - PAD.left - PAD.right;
  const ih = H - PAD.top - PAD.bottom;
  const x = (i: number) => PAD.left + (i * iw) / (pts.length - 1);
  const y = (v: number) => PAD.top + ih - ((v - y0) * ih) / (y1 - y0);

  const line = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.close).toFixed(1)}`).join(" ");
  const area = `${line} L${x(pts.length - 1).toFixed(1)},${PAD.top + ih} L${x(0).toFixed(1)},${PAD.top + ih} Z`;
  const ticks = niceTicks(y0, y1);
  const last = pts.length - 1;
  const xLabels = [...new Set([0, Math.floor(last / 2), last])];
  const active = hover ?? last;
  const a = pts[active];
  const tipLeft = Math.min(Math.max(x(active) - 75, 0), width - 150);
  // The tooltip sits just above the hovered point and follows the line. When the point is too
  // near the top for it to fit, it flips below the point instead.
  const tipAbove = y(a.close) > TIP_H + 16;

  return (
    <div ref={wrap} className="w-full select-none">
      <div className="relative">
        <svg
          width={width}
          height={H}
          role="img"
          aria-label={`Closing price over ${pts.length} sessions, from ${price(pts[0].close)} to ${price(pts[last].close)}`}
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
              <text
                x={PAD.left + iw + 8}
                y={y(t) + 4}
                fontSize="12.5"
                fill="var(--ink-3)"
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {t.toLocaleString("en-IN")}
              </text>
            </g>
          ))}
          {xLabels.map((i) => (
            <text
              key={i}
              x={x(i)}
              y={H - 6}
              fontSize="12.5"
              fill="var(--ink-3)"
              textAnchor={i === 0 ? "start" : i === last ? "end" : "middle"}
            >
              {shortDate(pts[i].date)}
            </text>
          ))}
          <path d={area} fill="var(--accent)" opacity="0.1" />
          <path d={line} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
          {hover !== null && (
            <line x1={x(active)} x2={x(active)} y1={PAD.top} y2={PAD.top + ih} stroke="var(--line-strong)" strokeWidth="1" />
          )}
          <circle cx={x(active)} cy={y(a.close)} r="4.5" fill="var(--accent)" stroke="var(--surface)" strokeWidth="2" />
        </svg>

        {hover !== null && (
          <div
            className="pointer-events-none absolute w-[150px] rounded-xl border border-line bg-surface px-3.5 py-2.5 text-xs shadow-card"
            style={{
              left: tipLeft,
              top: tipAbove ? y(a.close) - 14 : y(a.close) + 14,
              transform: tipAbove ? "translateY(-100%)" : undefined,
            }}
          >
            <div className="text-ink-3">{shortDate(a.date)}</div>
            <div className="text-lg font-bold tracking-tight">{price(a.close)}</div>
            {a.deliv_pct !== null && <div className="text-ink-3">{a.deliv_pct.toFixed(0)}% taken for delivery</div>}
          </div>
        )}
      </div>

      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-ink-3 hover:text-ink-2">Show as a table</summary>
        <div className="mt-2 max-h-64 overflow-auto rounded-lg border border-line">
          <table className="w-full text-left tabular-nums">
            <thead className="sticky top-0 bg-surface-2 text-ink-3">
              <tr>
                {["Date", "Close", "High", "Low", "Delivery"].map((h) => (
                  <th key={h} className="px-4 py-2 font-semibold">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {[...pts].reverse().map((b) => (
                <tr key={b.date} className="border-t border-line">
                  <td className="px-4 py-2">{shortDate(b.date)}</td>
                  <td className="px-4 py-2">{price(b.close)}</td>
                  <td className="px-4 py-2">{price(b.high)}</td>
                  <td className="px-4 py-2">{price(b.low)}</td>
                  <td className="px-4 py-2">{b.deliv_pct !== null ? `${b.deliv_pct.toFixed(0)}%` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}

// --- range control -------------------------------------------------------------------------
// The page already holds about a year of closes, so a range is a slice of what is in hand: no
// second request, and switching is instant. "Custom" is two dates over the same data.

const RANGES: { v: string; label: string; days: number | null }[] = [
  { v: "1w", label: "1W", days: 7 },
  { v: "1m", label: "1M", days: 30 },
  { v: "3m", label: "3M", days: 91 },
  { v: "6m", label: "6M", days: 182 },
  { v: "1y", label: "1Y", days: 365 },
  { v: "custom", label: "Custom", days: null },
];

function daysAgo(last: string, days: number): string {
  const d = new Date(`${last}T00:00:00`);
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

/** The chart with its own period buttons, and the move over whatever period is showing. */
export function PriceChartPanel({ bars }: { bars: Bar[] }) {
  const [range, setRange] = useState("6m");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");

  const first = bars[0]?.date ?? "";
  const last = bars[bars.length - 1]?.date ?? "";
  const chosen = RANGES.find((r) => r.v === range) ?? RANGES[3];
  const start = range === "custom" ? from || first : daysAgo(last, chosen.days ?? 182);
  const end = range === "custom" ? to || last : last;
  const shown = bars.filter((b) => b.date >= start && b.date <= end);

  const closes = shown.filter((b) => b.close !== null);
  const move =
    closes.length > 1 && closes[0].close ? (closes[closes.length - 1].close! / closes[0].close! - 1) * 100 : null;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className={segmentWrap} role="group" aria-label="Chart period">
          {RANGES.map((r) => (
            <button
              key={r.v}
              type="button"
              aria-pressed={range === r.v}
              onClick={() => setRange(r.v)}
              className={segmentBtn(range === r.v)}
            >
              {r.label}
            </button>
          ))}
        </div>
        {range === "custom" && (
          <div className="flex items-center gap-2">
            <input
              type="date"
              value={from || first}
              min={first}
              max={to || last}
              onChange={(e) => setFrom(e.target.value)}
              aria-label="From"
              className={controlClass}
            />
            <span className="t-meta">to</span>
            <input
              type="date"
              value={to || last}
              min={from || first}
              max={last}
              onChange={(e) => setTo(e.target.value)}
              aria-label="To"
              className={controlClass}
            />
          </div>
        )}
        {move !== null && (
          <span className="t-meta">
            <span className={`font-bold tabular-nums ${move > 0 ? "text-up" : move < 0 ? "text-down" : ""}`}>
              {move > 0 ? "+" : ""}
              {move.toFixed(1)}%
            </span>{" "}
            over {shown.length} sessions
          </span>
        )}
      </div>
      <PriceChart bars={shown} />
    </div>
  );
}
