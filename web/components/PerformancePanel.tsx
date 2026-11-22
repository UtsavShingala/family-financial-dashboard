"use client";

import { ErrorNote } from "@/components/States";
import { Card, SectionTitle } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { ValueChart } from "@/components/ValueChart";
import { qs } from "@/lib/api";
import { dateYear, pct, rupees, signedRupees } from "@/lib/format";
import type { PerformanceResponse } from "@/lib/types";

const PERIOD_LABEL: Record<string, string> = {
  "1w": "1 week",
  "1m": "1 month",
  "3m": "3 months",
  "6m": "6 months",
  "1y": "1 year",
  "3y": "3 years",
  "5y": "5 years",
};

const toneText = (v: number | null | undefined) =>
  v === null || v === undefined || Math.abs(v) < 0.005 ? "text-ink-2" : v > 0 ? "text-up" : "text-down";

/** Value over time, how today's holdings moved per period, and the same money in a Nifty fund. */
export function PerformancePanel({ owner, version }: { owner: string; version: number }) {
  const { data, error, stale } = useApi<PerformanceResponse>(`/portfolio/performance${qs({ owner, v: version })}`);

  if (error) return <ErrorNote message={error} />;
  if (!data || data.history.length === 0) return null;
  const b = data.benchmark;

  return (
    <div className={`space-y-6 transition-opacity ${stale ? "opacity-50" : ""}`}>
      <section className="space-y-4">
        <SectionTitle
          aside={
            data.from && data.to ? (
              <span className="t-meta">
                {dateYear(data.from)} to {dateYear(data.to)} · {data.sessions} sessions
              </span>
            ) : undefined
          }
        >
          Value over time
        </SectionTitle>
        <Card className="p-4 sm:p-6">
          <ValueChart points={data.history} />
          <p className="t-meta mt-3">
            Shown in today&apos;s share terms, so a split or bonus does not look like a fall. A purchase with no date is
            treated as held for the whole period. Dividends are not included.
          </p>
        </Card>
      </section>

      <div className="grid gap-x-10 gap-y-6 lg:grid-cols-2">
        <section className="space-y-4">
          <SectionTitle>How your stocks moved</SectionTitle>
          <Card className="overflow-hidden">
            {data.periods.length === 0 ? (
              <p className="t-meta p-5">Needs at least a week of price history. It is still loading.</p>
            ) : (
              <table className="w-full text-left">
                <thead className="t-overline border-b border-line bg-surface-2/60">
                  <tr>
                    <th className="px-5 py-3 font-[inherit]">Period</th>
                    <th className="px-5 py-3 text-right font-[inherit]">Your stocks</th>
                    <th className="px-5 py-3 text-right font-[inherit]">Nifty fund</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.periods.map((p) => (
                    <tr key={p.key}>
                      <td className="px-5 py-3 font-semibold">{PERIOD_LABEL[p.key]}</td>
                      <td className={`px-5 py-3 text-right text-[1.0625rem] font-bold tabular-nums ${toneText(p.pct)}`}>{pct(p.pct, 2)}</td>
                      <td className={`px-5 py-3 text-right font-semibold tabular-nums ${toneText(p.benchmark_pct)}`}>{pct(p.benchmark_pct, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
          <p className="t-meta">
            This is how the shares you hold today moved over each period, whether or not you owned them then.
          </p>
        </section>

        {b && (
          <section className="space-y-4">
            <SectionTitle>Same money in a Nifty fund</SectionTitle>
            <Card className="space-y-4 p-5 sm:p-6">
              {b.lots_covered === 0 ? (
                <p className="text-sm leading-relaxed text-ink-2">
                  Add the buy date to your purchases to see this. It puts the same rupees into a Nifty 50 index fund on
                  the same days and compares the result with your stocks.
                </p>
              ) : (
                <>
                  <div className="grid grid-cols-2 gap-5">
                    <div>
                      <div className="t-overline">Your stocks</div>
                      <div className="t-figure-md mt-2">{rupees(b.stocks_value)}</div>
                      <div className={`mt-1 text-sm font-bold tabular-nums ${toneText(b.stocks_pct)}`}>{pct(b.stocks_pct, 2)}</div>
                    </div>
                    <div>
                      <div className="t-overline">Nifty fund instead</div>
                      <div className="t-figure-md mt-2">{rupees(b.benchmark_value)}</div>
                      <div className={`mt-1 text-sm font-bold tabular-nums ${toneText(b.benchmark_pct)}`}>{pct(b.benchmark_pct, 2)}</div>
                    </div>
                  </div>
                  <p className="border-t border-line pt-4 text-[0.9375rem] leading-relaxed text-ink-2">
                    On {rupees(b.invested)} put in, your stocks are{" "}
                    <strong className={`font-bold ${toneText(b.ahead_by)}`}>{signedRupees(b.ahead_by)}</strong>{" "}
                    {(b.ahead_by ?? 0) >= 0 ? "ahead of" : "behind"} the index fund.
                  </p>
                </>
              )}
              {b.lots_covered > 0 && b.lots_skipped > 0 && (
                <p className="t-meta">
                  {b.lots_skipped} purchase{b.lots_skipped === 1 ? " is" : "s are"} left out: no buy date, bought before{" "}
                  {data.from ? dateYear(data.from) : "our price history starts"}, or no NSE price.
                </p>
              )}
            </Card>
          </section>
        )}
      </div>
    </div>
  );
}
