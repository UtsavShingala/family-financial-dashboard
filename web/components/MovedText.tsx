import { ArrowDownRight, ArrowUpRight, Clock, Minus } from "@/components/Icons";
import { pct } from "@/lib/format";
import type { FilingEvent } from "@/lib/types";

/**
 * "Has it already moved?" The one place green and red appear. Direction is never colour alone:
 * the sign and the arrow say the same thing.
 */
export function MovedText({ e }: { e: Pick<FilingEvent, "moved" | "moved_reason" | "precedent"> }) {
  const { moved, moved_reason: reason, precedent } = e;
  let main: React.ReactNode;

  if (moved) {
    const flat = Math.abs(moved.stock_pct) < 0.5;
    const up = moved.stock_pct > 0;
    const tone = flat ? "text-ink-2" : up ? "text-up" : "text-down";
    const Icon = flat ? Minus : up ? ArrowUpRight : ArrowDownRight;
    const vs = moved.vs_market_pct;
    main = (
      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
        <span className={`inline-flex items-center gap-1 text-base font-semibold ${tone}`}>
          <Icon className="h-4 w-4 self-center" />
          {pct(moved.stock_pct)}
        </span>
        <span className="text-xs text-ink-3">
          since the filing · {moved.sessions} session{moved.sessions === 1 ? "" : "s"}
          {vs !== null && (
            <>
              {" "}
              · <span className="text-ink-2">{pct(vs)}</span> vs the market
            </>
          )}
        </span>
      </div>
    );
  } else {
    main = (
      <div className="flex items-center gap-1.5 text-xs text-ink-3">
        <Clock className="h-3.5 w-3.5" />
        {reason === "no_price_data"
          ? "No price data: this stock is not listed on NSE"
          : "Not traded on this news yet: the next session has not closed"}
      </div>
    );
  }

  return (
    <div>
      {main}
      {precedent && (
        <p className="mt-1 text-xs text-ink-3">
          Last {precedent.n} similar filing{precedent.n === 1 ? "" : "s"} by this company: median{" "}
          <span className="text-ink-2">{pct(precedent.median_ret_5d)}</span> over 5 sessions
          {precedent.gave_back > 0 && `, ${precedent.gave_back} gave the first-day move back`}.
        </p>
      )}
    </div>
  );
}
