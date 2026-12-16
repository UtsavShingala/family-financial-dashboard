"use client";

import { Card, SectionTitle } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { dateYear, pct } from "@/lib/format";
import type { GoldResponse } from "@/lib/types";

// Gold on the days the holdings fell. Facts about the same past days, not a suggestion to own any.

export function GoldCard({ owner }: { owner: string }) {
  const { data } = useApi<GoldResponse>(`/portfolio/gold${qs({ owner })}`);
  if (!data || data.empty) return null;
  const [none, ...mixes] = data.mixes;
  const cell = "text-right tabular-nums";
  return (
    <section className="space-y-4">
      <SectionTitle aside={<span className="t-meta">since {dateYear(data.from)}</span>}>Gold on the same days</SectionTitle>
      <Card className="space-y-5 p-5 sm:p-6">
        <p className="text-[0.9375rem] leading-relaxed text-ink-2">
          Week to week, gold has moved almost apart from your holdings: a correlation of{" "}
          <strong className="text-ink">{data.corr_mine.toFixed(2)}</strong>, where 1 is in step and 0 is unrelated. On your {data.bad_days.days}{" "}
          worst days, when the holdings lost {Math.abs(data.bad_days.mine_pct).toFixed(1)}% on average, gold moved{" "}
          <strong className="text-ink">{pct(data.bad_days.other_pct, 1)}</strong> and rose on {Math.round(data.bad_days.other_up * 100)}% of them.
          It is not calm itself: it swings about {data.gold_vol_pct.toFixed(0)}% a year.
        </p>
        <div className="grid gap-x-10 gap-y-5 lg:grid-cols-2">
          <table className="w-full text-[0.875rem]">
            <caption className="t-overline pb-2 text-left">Start to end of each bad stretch</caption>
            <thead className="t-meta">
              <tr className="border-b border-line">
                <th className="py-1.5 text-left font-semibold">Stretch</th>
                <th className={`py-1.5 font-semibold ${cell}`}>Yours</th>
                <th className={`py-1.5 font-semibold ${cell}`}>Nifty fund</th>
                <th className={`py-1.5 font-semibold ${cell}`}>Gold</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.episodes.map((e) => (
                <tr key={e.name}>
                  <td className="py-2 font-semibold">{e.name}</td>
                  <td className={`py-2 ${cell}`}>{pct(e.mine, 1)}</td>
                  <td className={`py-2 ${cell}`}>{pct(e.market, 1)}</td>
                  <td className={`py-2 font-semibold ${cell}`}>{pct(e.gold, 1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <table className="w-full text-[0.875rem]">
            <caption className="t-overline pb-2 text-left">The same years with part of the money in gold</caption>
            <thead className="t-meta">
              <tr className="border-b border-line">
                <th className="py-1.5 text-left font-semibold">In gold</th>
                <th className={`py-1.5 font-semibold ${cell}`}>Yearly swing</th>
                <th className={`py-1.5 font-semibold ${cell}`}>Deepest fall</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {[none, ...mixes].map((m) => (
                <tr key={m.part}>
                  <td className="py-2 font-semibold">{m.part === 0 ? "None" : `${Math.round(m.part * 100)}%`}</td>
                  <td className={`py-2 ${cell}`}>{m.vol_pct.toFixed(1)}%</td>
                  <td className={`py-2 ${cell}`}>{pct(m.worst_pct, 1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="t-meta">
          {data.name}. Today&apos;s holdings in today&apos;s proportions, on the same past days. What gold did in three falls says what it did in those
          three, not what it will do in the next.
        </p>
      </Card>
    </section>
  );
}
