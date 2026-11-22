"use client";

import { useEffect, useRef, useState } from "react";
import { controlClass, segmentBtn, segmentWrap } from "@/components/ui";
import { dateYear, price } from "@/lib/format";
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

/** A line or a set of levels drawn over the price. Each one is labelled, never colour alone. */
export interface Overlay {
  key: string;
  label: string;
  color: string;
  dash?: string;
  /** One value per drawn bar, or null where there is not enough history yet. */
  points?: (number | null)[];
  /** Horizontal lines: a price the stock has turned at before. */
  levels?: { value: number; label: string }[];
}

export function PriceChart({ bars, overlays = [] }: { bars: Bar[]; overlays?: Overlay[] }) {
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

  const drawn = [
    ...pts.map((p) => p.close),
    ...overlays.flatMap((o) => [
      ...(o.points ?? []).filter((v): v is number => v !== null),
      ...(o.levels ?? []).map((l) => l.value),
    ]),
  ];
  const lo = Math.min(...drawn);
  const hi = Math.max(...drawn);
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
              {dateYear(pts[i].date)}
            </text>
          ))}
          {overlays.map((o) => (
            <g key={o.key}>
              {o.points && (
                <path
                  d={o.points
                    .map((v, i) => (v === null ? null : `${i && o.points![i - 1] !== null ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`))
                    .filter(Boolean)
                    .join(" ")}
                  fill="none"
                  stroke={o.color}
                  strokeWidth="1.5"
                  strokeDasharray={o.dash}
                  strokeLinejoin="round"
                  opacity="0.9"
                />
              )}
              {(o.levels ?? []).map((l) => (
                <g key={`${o.key}-${l.value}`}>
                  <line
                    x1={PAD.left}
                    x2={PAD.left + iw}
                    y1={y(l.value)}
                    y2={y(l.value)}
                    stroke={o.color}
                    strokeWidth="1.5"
                    strokeDasharray={o.dash ?? "4 3"}
                    opacity="0.75"
                  />
                  <text x={PAD.left + 4} y={y(l.value) - 4} fontSize="11.5" fill={o.color} style={{ fontVariantNumeric: "tabular-nums" }}>
                    {l.label}
                  </text>
                </g>
              ))}
            </g>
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
            <div className="text-ink-3">{dateYear(a.date)}</div>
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
                  <td className="px-4 py-2">{dateYear(b.date)}</td>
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


// --- what traders draw on a chart -----------------------------------------------------------
// Every line here is arithmetic on the closes we already hold: no indicator library, no feed.
// Nothing is drawn until it is asked for, because a chart with five lines on it by default
// answers a question nobody asked.

/** The average close of the last n sessions, at each session. Null until there are n of them. */
export function movingAverage(values: number[], n: number): (number | null)[] {
  const out: (number | null)[] = [];
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    sum += values[i];
    if (i >= n) sum -= values[i - n];
    out.push(i >= n - 1 ? sum / n : null);
  }
  return out;
}

/**
 * Prices the stock has turned at more than once: the levels traders call support and resistance.
 *
 * A turning point is a session whose high is the highest, or whose low is the lowest, of the
 * `reach` sessions either side of it. Turning points within `tolerance` of each other are the
 * same level, and a level counts only if the stock turned there at least twice — one turn is a
 * date, not a level. The levels nearest today's price are the ones worth drawing.
 */
export function swingLevels(
  bars: Bar[],
  { reach = 6, tolerance = 0.02, most = 3 } = {},
): { value: number; label: string }[] {
  const turns: number[] = [];
  for (let i = reach; i < bars.length - reach; i++) {
    const window = bars.slice(i - reach, i + reach + 1);
    const high = bars[i].high;
    const low = bars[i].low;
    if (high !== null && window.every((b) => (b.high ?? -Infinity) <= high)) turns.push(high);
    if (low !== null && window.every((b) => (b.low ?? Infinity) >= low)) turns.push(low);
  }
  const clusters: number[][] = [];
  for (const t of turns.sort((a, b) => a - b)) {
    const open = clusters[clusters.length - 1];
    if (open && t / open[0] - 1 <= tolerance) open.push(t);
    else clusters.push([t]);
  }
  const price = bars[bars.length - 1]?.close ?? 0;
  return clusters
    .filter((c) => c.length >= 2)
    .map((c) => ({ value: c.reduce((a, b) => a + b, 0) / c.length, touches: c.length }))
    .sort((a, b) => Math.abs(a.value - price) - Math.abs(b.value - price))
    .slice(0, most)
    .map((l) => ({
      value: l.value,
      label: `${l.value < price ? "held" : "stalled"} at ${Math.round(l.value).toLocaleString("en-IN")} · ${l.touches} times`,
    }));
}

// --- range control -------------------------------------------------------------------------
// The page holds the whole price history (2020 on), so a range is a slice of what is in hand: no
// second request, and switching is instant. "Custom" is two dates over the same data.

const RANGES: { v: string; label: string; days: number | null }[] = [
  { v: "1w", label: "1W", days: 7 },
  { v: "1m", label: "1M", days: 30 },
  { v: "3m", label: "3M", days: 91 },
  { v: "6m", label: "6M", days: 182 },
  { v: "1y", label: "1Y", days: 365 },
  { v: "3y", label: "3Y", days: 1096 },
  { v: "5y", label: "5Y", days: 1827 },
  { v: "custom", label: "Custom", days: null },
];

function daysAgo(last: string, days: number): string {
  const d = new Date(`${last}T00:00:00`);
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

// Off by default, one chip each. Averages are worked out over the whole history we hold, not
// over the window on screen, so a 200-day line is a real 200-day line at the left edge too.
const LINES: { key: string; label: string; hint: string; color: string; dash?: string; days?: number }[] = [
  { key: "ma20", label: "20-day average", hint: "the short trend", color: "var(--tier-2)", days: 20 },
  { key: "ma50", label: "50-day average", hint: "the medium trend", color: "var(--warn-mark)", days: 50 },
  { key: "ma200", label: "200-day average", hint: "the long trend", color: "var(--ink-3)", dash: "5 4", days: 200 },
  { key: "levels", label: "Support & resistance", hint: "prices it has turned at before", color: "var(--tier-5)", dash: "4 3" },
  { key: "hilo", label: "Highest & lowest", hint: "of the period on screen", color: "var(--line-strong)", dash: "2 4" },
];

/** The chart with its own period buttons, and the move over whatever period is showing. */
export function PriceChartPanel({ bars }: { bars: Bar[] }) {
  const [range, setRange] = useState("6m");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [on, setOn] = useState<string[]>([]);  // nothing drawn until it is asked for

  const first = bars[0]?.date ?? "";
  const last = bars[bars.length - 1]?.date ?? "";
  const chosen = RANGES.find((r) => r.v === range) ?? RANGES[3];
  const start = range === "custom" ? from || first : daysAgo(last, chosen.days ?? 182);
  const end = range === "custom" ? to || last : last;
  const shown = bars.filter((b) => b.date >= start && b.date <= end);

  // averages come from the whole history, then are cut to the window, so the line is correct
  // at the left edge instead of starting a month in
  const all = bars.filter((b) => b.close !== null);
  const firstShown = all.findIndex((b) => b.date >= start);
  const overlays: Overlay[] = [];
  for (const l of LINES.filter((l) => on.includes(l.key))) {
    if (l.days) {
      const series = movingAverage(all.map((b) => b.close as number), l.days);
      overlays.push({ key: l.key, label: l.label, color: l.color, dash: l.dash, points: series.slice(Math.max(0, firstShown)) });
    } else if (l.key === "levels") {
      overlays.push({ key: l.key, label: l.label, color: l.color, dash: l.dash, levels: swingLevels(shown) });
    } else {
      const highs = shown.map((b) => b.high).filter((v): v is number => v !== null);
      const lows = shown.map((b) => b.low).filter((v): v is number => v !== null);
      if (highs.length && lows.length) {
        overlays.push({
          key: l.key,
          label: l.label,
          color: l.color,
          dash: l.dash,
          levels: [
            { value: Math.max(...highs), label: `highest ${Math.round(Math.max(...highs)).toLocaleString("en-IN")}` },
            { value: Math.min(...lows), label: `lowest ${Math.round(Math.min(...lows)).toLocaleString("en-IN")}` },
          ],
        });
      }
    }
  }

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
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="t-overline mr-1">Draw</span>
        {LINES.map((l) => {
          const active = on.includes(l.key);
          return (
            <button
              key={l.key}
              type="button"
              aria-pressed={active}
              title={l.hint}
              onClick={() => setOn(active ? on.filter((k) => k !== l.key) : [...on, l.key])}
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[0.75rem] font-semibold transition-colors ${
                active ? "border-accent bg-accent-wash text-accent-ink" : "border-line text-ink-3 hover:border-line-strong hover:text-ink-2"
              }`}
            >
              <span className="h-0.5 w-3.5 rounded" style={{ background: l.color }} aria-hidden />
              {l.label}
            </button>
          );
        })}
        {on.length > 0 && (
          <button type="button" onClick={() => setOn([])} className="ml-1 text-[0.75rem] font-semibold text-ink-3 hover:text-ink">
            Clear
          </button>
        )}
      </div>

      <PriceChart bars={shown} overlays={overlays} />
    </div>
  );
}
