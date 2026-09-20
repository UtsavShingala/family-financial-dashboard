import { TIER_LABEL, ratio as fmtRatio } from "@/lib/format";
import type { Tier } from "@/lib/types";

// The headline of every event: how big is this next to the company itself?
// Form: a meter (one ratio against a limit). The fill is one navy hue that gets stronger with
// size, because event size is ordinal and is neither good nor bad. Green and red never appear
// here; they are reserved for price direction.

export const TIER_STEP: Partial<Record<Tier, string>> = {
  LOW: "var(--tier-1)",
  MEDIUM: "var(--tier-2)",
  HIGH: "var(--tier-3)",
  VERY_HIGH: "var(--tier-4)",
  EXTREME: "var(--tier-5)",
};

// log scale, 1% of the company -> 0, 100% -> full. Same scale the score uses.
const FLOOR = 0.01;
const CAP = 1;
export function meterPosition(r: number): number {
  if (r <= FLOOR) return 0.02;
  return Math.min(1, Math.log(r / FLOOR) / Math.log(CAP / FLOOR));
}
const TICKS = [0.05, 0.15, 0.5]; // tier boundaries, drawn as gaps in the track

export function RatioMeter({ value, tier }: { value: number | null; tier: Tier }) {
  if (value === null) {
    return (
      <div className="w-full">
        <div className="t-overline">Size</div>
        <div className="mt-2 text-lg font-bold text-ink-2">
          {tier === "NOT_MATERIAL" ? "Not a business event" : "Not known"}
        </div>
        <div className="t-meta mt-1">
          {tier === "NOT_MATERIAL"
            ? "Filed under this heading, but it is a regulator's or court's order."
            : "The filing gives no amount we could verify."}
        </div>
      </div>
    );
  }
  const pos = meterPosition(value);
  const color = TIER_STEP[tier] ?? "var(--tier-1)";
  return (
    <div className="w-full">
      <div className="t-overline">Size vs the company</div>
      <div className="mt-2 flex items-baseline gap-2">
        <span className="t-figure-xl">{fmtRatio(value)}</span>
        <span className="t-meta">of its value</span>
      </div>
      <div
        className="relative mt-3 h-2.5 w-full overflow-hidden rounded-full bg-track"
        role="meter"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.min(100, Math.round(value * 100))}
        aria-label={`${fmtRatio(value)} of company value: ${TIER_LABEL[tier]}`}
      >
        <div
          className="h-full rounded-full transition-[width] duration-500"
          style={{ width: `${pos * 100}%`, background: color }}
        />
        {TICKS.map((t) => (
          <span
            key={t}
            className="absolute top-0 h-full w-[2px] bg-surface"
            style={{ left: `${meterPosition(t) * 100}%` }}
          />
        ))}
      </div>
      <div className="mt-2 flex items-center gap-2">
        <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: color }} />
        <span className="text-sm font-bold text-ink">{TIER_LABEL[tier]}</span>
      </div>
    </div>
  );
}

/** The scale legend for the meter: five steps of one hue, with their thresholds. */
export function TierLegend() {
  const rows: [Tier, string][] = [
    ["LOW", "under 5%"],
    ["MEDIUM", "5 to 15%"],
    ["HIGH", "15 to 50%"],
    ["VERY_HIGH", "50 to 100%"],
    ["EXTREME", "over 100%"],
  ];
  return (
    <ul className="space-y-2">
      {rows.map(([tier, range]) => (
        <li key={tier} className="flex items-center gap-2.5 text-sm">
          <span className="h-2.5 w-7 shrink-0 rounded-full" style={{ background: TIER_STEP[tier] }} />
          <span className="font-semibold text-ink">{TIER_LABEL[tier]}</span>
          <span className="t-meta ml-auto whitespace-nowrap">{range}</span>
        </li>
      ))}
    </ul>
  );
}
