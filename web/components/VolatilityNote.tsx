import { pct } from "@/lib/format";
import type { Volatility } from "@/lib/types";

// How big this stock's daily moves are right now, from a GARCH(1,1) fit on its last four years,
// and how unusual its last session was for it. Not a forecast of direction.

export function sigmaLine(v: Volatility): string {
  return `${pct(v.today_move_pct, 1)} last session: a ${Math.abs(v.today_sigma).toFixed(1)}σ day, ${v.words}`;
}

export function VolatilityNote({ v, symbol }: { v: Volatility; symbol: string }) {
  const stormy = v.now_pct > v.long_run_pct * 1.25;
  const calm = v.now_pct < v.long_run_pct * 0.8;
  const unusual = Math.abs(v.today_sigma) >= 2;
  return (
    <p className={`rounded-xl px-4 py-3 text-[0.9375rem] leading-relaxed ${unusual ? "bg-warn-wash text-warn-ink" : "bg-surface-2 text-ink-2"}`}>
      <strong className={unusual ? "" : "text-ink"}>{sigmaLine(v)}</strong> for {symbol} at its current swing size. A typical day now moves it about{" "}
      <strong>±{v.now_pct.toFixed(1)}%</strong>
      {stormy ? `, well above its normal ±${v.long_run_pct.toFixed(1)}%` : calm ? `, calmer than its normal ±${v.long_run_pct.toFixed(1)}%` : `, close to its normal ±${v.long_run_pct.toFixed(1)}%`}
      {v.half_life_days !== null && `; a stormy spell here halves in about ${Math.round(v.half_life_days)} sessions`}.
      <span className="t-meta block">GARCH(1,1) on {v.sessions} sessions. σ measures size, not direction.</span>
    </p>
  );
}
