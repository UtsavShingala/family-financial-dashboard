import { dateYear, price, shortDate } from "@/lib/format";
import type { ExpectedMove } from "@/lib/types";

// What the options market priced: the at-the-money straddle, its Black-Scholes implied volatility,
// and the move that implies by expiry (about one standard deviation: roughly two times in three
// the stock ends inside it). Around results, the part priced for the results day alone.

export function ExpectedMoveNote({ m }: { m: ExpectedMove }) {
  return (
    <p className="rounded-xl bg-surface-2 px-4 py-3 text-[0.9375rem] leading-relaxed text-ink-2">
      <strong className="text-ink">
        The options market prices a move of about ±{m.move_pct.toFixed(1)}% ({price(m.move_rs)}) either way by {dateYear(m.expiry)}
      </strong>
      {m.results_date && m.event_move_pct !== null
        ? m.event_move_pct > 0
          ? `, of which about ±${m.event_move_pct.toFixed(1)}% is for the results on ${shortDate(m.results_date)}`
          : `; it prices no extra move for the results on ${shortDate(m.results_date)}`
        : ""}
      .
      <span className="t-meta block">
        From the {price(m.strike)} straddle costing {price(m.straddle)} ({m.days} days to expiry): implied volatility {m.iv_pct}% a year, Black-Scholes.
        Roughly two times in three a stock ends inside this range. Read {dateYear(m.as_of)}; it says how far, not which way.
      </span>
    </p>
  );
}
