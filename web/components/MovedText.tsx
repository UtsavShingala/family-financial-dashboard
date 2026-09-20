import { pct } from "@/lib/format";
import type { FilingEvent } from "@/lib/types";

/** "Has it already moved?" in plain words. */
export function MovedText({ e }: { e: Pick<FilingEvent, "moved" | "moved_reason" | "precedent"> }) {
  const { moved, moved_reason: reason, precedent } = e;
  let main: React.ReactNode;
  if (moved) {
    const up = moved.stock_pct > 0;
    const color =
      Math.abs(moved.stock_pct) < 0.5
        ? "text-zinc-600 dark:text-zinc-300"
        : up
          ? "text-emerald-700 dark:text-emerald-400"
          : "text-red-700 dark:text-red-400";
    main = (
      <>
        <span className={`font-semibold ${color}`}>{pct(moved.stock_pct)}</span>
        <span className="text-zinc-500">
          {" "}
          since the filing
          {moved.vs_market_pct !== null && <> ({pct(moved.vs_market_pct)} vs the market)</>},{" "}
          {moved.sessions} session{moved.sessions === 1 ? "" : "s"}
        </span>
      </>
    );
  } else if (reason === "no_price_data") {
    main = <span className="text-zinc-500">No price data: not listed on NSE</span>;
  } else {
    main = <span className="text-zinc-500">First session after the filing has not closed yet</span>;
  }
  return (
    <div className="text-sm">
      {main}
      {precedent && (
        <div className="text-xs text-zinc-500">
          Last {precedent.n} similar filing{precedent.n === 1 ? "" : "s"} by this company: median{" "}
          {pct(precedent.median_ret_5d)} over 5 sessions, {precedent.gave_back} gave it back
        </div>
      )}
    </div>
  );
}
