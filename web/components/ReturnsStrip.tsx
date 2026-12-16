"use client";

import { Card, StatTile } from "@/components/ui";
import { dateYear, pct, rupees, signedRupees } from "@/lib/format";
import type { PortfolioResponse } from "@/lib/types";

// What the family has made beyond today's paper profit: profit already realised by selling,
// cash dividends, and the yearly rate of return on the real cash flows (XIRR), which needs every
// purchase to have a date. Each figure says what it covers.

export function ReturnsStrip({ data }: { data: PortfolioResponse }) {
  const t = data.totals;
  const since = dateYear(data.dividends_since);
  const assumed = t.dividends_assumed > 0; // some purchases have no date, so "received" would be a guess
  return (
    <div className="space-y-3">
      <Card className="grid grid-cols-1 sm:grid-cols-3 sm:divide-x sm:divide-line">
        <div className="p-5 sm:px-6">
          <StatTile
            size="md"
            label="Profit realised"
            value={t.sales_count ? signedRupees(t.realised_pnl) : "—"}
            tone={t.realised_pnl > 0 ? "up" : t.realised_pnl < 0 ? "down" : undefined}
            hint={t.sales_count ? `from ${t.sales_count} sale${t.sales_count === 1 ? "" : "s"}, oldest purchases first` : "no sales recorded yet"}
          />
        </div>
        <div className="p-5 sm:px-6">
          <StatTile
            size="md"
            label={assumed ? "Dividends, if held since 2024" : "Dividends"}
            value={rupees(t.dividends)}
            hint={
              assumed
                ? `ex-dates since ${since}. ${t.undated_purchases} purchases have no buy date, so ${rupees(t.dividends_assumed)} of it assumes you already held them`
                : `ex-dates since ${since}; earlier ones are not on record`
            }
          />
        </div>
        <div className="p-5 sm:px-6">
          <StatTile
            size="md"
            label="Yearly return (XIRR)"
            value={t.xirr_pct !== null ? pct(t.xirr_pct, 1) : "—"}
            tone={t.xirr_pct !== null ? (t.xirr_pct >= 0 ? "up" : "down") : undefined}
            hint={t.xirr_pct !== null ? "on the real dates and amounts, dividends included" : `needs buy dates: ${t.xirr_missing}`}
          />
        </div>
      </Card>

      {(data.dividends.length > 0 || data.closed.length > 0) && (
        <details className="rounded-xl border border-line bg-surface px-5 py-3 text-sm sm:px-6">
          <summary className="cursor-pointer font-semibold text-ink-2 hover:text-ink">
            {data.dividends.length} dividend{data.dividends.length === 1 ? "" : "s"}
            {data.closed.length ? ` · ${data.closed.length} compan${data.closed.length === 1 ? "y" : "ies"} sold completely` : ""}
          </summary>
          {data.dividends.length > 0 && (
            <ul className="mt-3 divide-y divide-line">
              {data.dividends.map((d) => (
                <li key={`${d.isin}-${d.ex_date}-${d.per_share}`} className="flex justify-between gap-3 py-1.5 tabular-nums">
                  <span>
                    <strong>{d.symbol}</strong> · ex {dateYear(d.ex_date)} · ₹{d.per_share} × {d.qty.toLocaleString("en-IN")}
                  </span>
                  <strong>{rupees(d.amount)}</strong>
                </li>
              ))}
            </ul>
          )}
          {data.closed.length > 0 && (
            <ul className="mt-3 divide-y divide-line border-t border-line pt-2">
              {data.closed.map((c) => (
                <li key={c.isin} className="flex justify-between gap-3 py-1.5 tabular-nums">
                  <span>
                    <strong>{c.symbol ?? c.name}</strong> · sold completely
                  </span>
                  <strong className={(c.realised_pnl ?? 0) >= 0 ? "text-up" : "text-down"}>{signedRupees(c.realised_pnl)}</strong>
                </li>
              ))}
            </ul>
          )}
        </details>
      )}
    </div>
  );
}
