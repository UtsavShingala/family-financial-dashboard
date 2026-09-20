import { TIER_LABEL } from "@/lib/format";
import type { Tier } from "@/lib/types";

const TIER_STYLE: Record<Tier, string> = {
  EXTREME: "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300",
  VERY_HIGH: "bg-orange-100 text-orange-800 dark:bg-orange-950 dark:text-orange-300",
  HIGH: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
  MEDIUM: "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300",
  LOW: "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300",
  UNKNOWN: "bg-zinc-100 text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400",
  NOT_MATERIAL: "bg-zinc-100 text-zinc-400 line-through dark:bg-zinc-800",
};

export function TierBadge({ tier }: { tier: Tier }) {
  return (
    <span className={`inline-block rounded px-1.5 py-0.5 text-[11px] font-medium ${TIER_STYLE[tier]}`}>
      {TIER_LABEL[tier] ?? tier}
    </span>
  );
}

export function LiquidityBadge({
  isSme,
  isIlliquid,
  group,
}: {
  isSme: boolean | null;
  isIlliquid: boolean | null;
  group: string | null;
}) {
  if (isSme) {
    return (
      <span
        title="SME platform: trades in fixed lots with thin volume"
        className="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-medium text-amber-800 dark:bg-amber-950 dark:text-amber-300"
      >
        SME
      </span>
    );
  }
  if (isIlliquid) {
    return (
      <span
        title="Restricted or thinly traded group"
        className="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-medium text-amber-800 dark:bg-amber-950 dark:text-amber-300"
      >
        Thin · {group ?? "?"}
      </span>
    );
  }
  return group ? (
    <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-[11px] text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400">
      Group {group}
    </span>
  ) : null;
}
