import type { Bar } from "@/lib/types";

/** Dependency-free close-price line. Enough until there is a year of history to chart properly. */
export function Sparkline({ bars, width = 320, height = 72 }: { bars: Bar[]; width?: number; height?: number }) {
  const closes = bars.map((b) => b.close).filter((c): c is number => c !== null);
  if (closes.length < 2) {
    return <div className="text-xs text-zinc-400">Not enough price history yet</div>;
  }
  const min = Math.min(...closes);
  const max = Math.max(...closes);
  const span = max - min || 1;
  const pad = 4;
  const pts = closes.map((c, i) => {
    const x = pad + (i * (width - 2 * pad)) / (closes.length - 1);
    const y = height - pad - ((c - min) * (height - 2 * pad)) / span;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const up = closes[closes.length - 1] >= closes[0];
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="h-[72px] w-full max-w-[320px]"
      role="img"
      aria-label={`Closing price over the last ${closes.length} sessions`}
    >
      <polyline
        points={pts.join(" ")}
        fill="none"
        strokeWidth="2"
        strokeLinejoin="round"
        strokeLinecap="round"
        className={up ? "stroke-emerald-600" : "stroke-red-600"}
      />
    </svg>
  );
}
