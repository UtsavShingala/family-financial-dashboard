import { TIER_LABEL, ratio as fmtRatio } from "@/lib/format";
import type { Tier } from "@/lib/types";

// The headline of every event: how big is this next to the company itself?
// Form: a meter (one ratio against a limit). The fill is one blue hue that gets stronger with
// size, because event size is ordinal and is neither good nor bad. Green and red never appear
// here; they are reserved for price direction.

const TIER_STEP: Partial<Record<Tier, string>> = {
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

export function RatioMeter({
  value,
  tier,
  compact = false,
}: {
  value: number | null;
  tier: Tier;
  compact?: boolean;
}) {
  if (value === null) {
    return (
      <div className={compact ? "" : "w-full"}>
        <div className="text-sm font-medium text-ink-3">
          {tier === "NOT_MATERIAL" ? "Not a business event" : "Size not known"}
        </div>
        {!compact && (
          <div className="mt-1 text-xs leading-snug text-ink-3">
            {tier === "NOT_MATERIAL"
              ? "Filed under this heading, but it is a regulator's or court's order."
              : "The filing gives no amount we could verify."}
          </div>
        )}
      </div>
    );
  }
  const pos = meterPosition(value);
  const over = value > CAP;
  const color = TIER_STEP[tier] ?? "var(--tier-1)";
  return (
    <div className="w-full">
      <div className="flex items-baseline gap-1.5">
        <span className="text-[28px] font-semibold leading-none tracking-tight">
          {fmtRatio(value)}
        </span>
        <span className="text-xs text-ink-3">of company value</span>
      </div>
      <div
        className="relative mt-2.5 h-2 w-full overflow-hidden rounded-full bg-track"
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
      <div className="mt-1.5 flex items-center justify-between text-[11px] text-ink-3">
        <span className="font-medium text-ink-2">{TIER_LABEL[tier]}</span>
        <span>{over ? "more than the whole company" : "1% → 100%"}</span>
      </div>
    </div>
  );
}

/** The scale legend for the meter: five steps of one hue, with their thresholds. */
export function TierLegend() {
  const rows: [Tier, string][] = [
    ["LOW", "under 5%"],
    ["MEDIUM", "5% to 15%"],
    ["HIGH", "15% to 50%"],
    ["VERY_HIGH", "50% to 100%"],
    ["EXTREME", "over 100%"],
  ];
  return (
    <ul className="space-y-1.5">
      {rows.map(([tier, range]) => (
        <li key={tier} className="flex items-center gap-2 text-xs">
          <span className="h-2.5 w-6 rounded-full" style={{ background: TIER_STEP[tier] }} />
          <span className="text-ink-2">{TIER_LABEL[tier]}</span>
          <span className="ml-auto text-ink-3">{range}</span>
        </li>
      ))}
    </ul>
  );
}
