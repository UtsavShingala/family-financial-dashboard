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
      <div className="flex flex-wrap items-baseline gap-x-2.5 gap-y-0.5">
        <span className={`inline-flex items-center gap-1 text-xl font-bold tracking-tight ${tone}`}>
          <Icon className="h-5 w-5 self-center" />
          {pct(moved.stock_pct)}
        </span>
        <span className="t-meta">
          since the filing, over {moved.sessions} session{moved.sessions === 1 ? "" : "s"}
          {vs !== null && (
            <>
              {" · "}
              <span className="font-semibold text-ink-2">{pct(vs)}</span> against the market
            </>
          )}
        </span>
      </div>
    );
  } else {
    main = (
      <div className="t-meta flex items-center gap-2">
        <Clock />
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
        <p className="t-meta mt-1">
          Last {precedent.n} similar filing{precedent.n === 1 ? "" : "s"} by this company: median{" "}
          <span className="font-semibold text-ink-2">{pct(precedent.median_ret_5d)}</span> over 5
          sessions
          {precedent.gave_back > 0 && `, ${precedent.gave_back} gave the first-day move back`}.
        </p>
      )}
    </div>
  );
}
