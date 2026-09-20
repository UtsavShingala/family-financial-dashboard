import { AlertTriangle } from "@/components/Icons";

/**
 * Liquidity is a status, not an identity: it ships as icon + label on an amber wash, never as
 * colour alone. A normal mainboard stock shows nothing at all, so the warning means something.
 */
export function LiquidityBadge({
  isSme,
  isIlliquid,
  group,
}: {
  isSme: boolean | null;
  isIlliquid: boolean | null;
  group: string | null;
}) {
  if (!isSme && !isIlliquid) return null;
  const label = isSme ? "SME platform" : `Thinly traded${group ? ` · ${group}` : ""}`;
  const title = isSme
    ? "Listed on the SME platform: trades in fixed lots with thin volume. A large ratio here is not an opportunity by itself."
    : "Restricted or thinly traded group: hard to buy or sell at the quoted price.";
  return (
    <span
      title={title}
      className="inline-flex items-center gap-1 rounded-md bg-warn-wash px-2 py-0.5 text-xs font-semibold text-warn-ink"
    >
      <AlertTriangle className="h-3.5 w-3.5" />
      {label}
    </span>
  );
}
