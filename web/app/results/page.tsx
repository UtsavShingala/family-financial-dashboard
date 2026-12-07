"use client";

import Link from "next/link";
import { useState } from "react";
import { ALL_INDEX, IndexPicker, useIndexes } from "@/components/IndexPicker";
import { MineToggle } from "@/components/MineToggle";
import { CardSkeletons, Empty, ErrorNote } from "@/components/States";
import { Card, Chip, PageHeader, SectionTitle, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { crore, inDays, pct, shortDate, splitAmount, weekday } from "@/lib/format";
import type { ResultsResponse } from "@/lib/types";

type Meeting = ResultsResponse["meetings"][number];
type Action = ResultsResponse["corporate_actions"][number];

/** NSE often sends two notices for one meeting. Show one row per company per day. */
function mergeMeetings(list: Meeting[]): Meeting[] {
  const bySymbol = new Map<string, Meeting>();
  for (const m of list) {
    const seen = bySymbol.get(m.symbol);
    if (!seen) {
      bySymbol.set(m.symbol, m);
      continue;
    }
    bySymbol.set(m.symbol, {
      ...seen,
      is_results: seen.is_results || m.is_results,
      description:
        (m.description?.length ?? 0) > (seen.description?.length ?? 0) ? m.description : seen.description,
    });
  }
  return [...bySymbol.values()];
}

function groupBy<T>(rows: T[], key: (r: T) => string): [string, T[]][] {
  const out = new Map<string, T[]>();
  for (const r of rows) out.set(key(r), [...(out.get(key(r)) ?? []), r]);
  return [...out.entries()];
}

function DayHeader({ date, daysAway, count }: { date: string; daysAway: number; count: number }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-line bg-surface-2/60 px-5 py-3">
      <div className="flex flex-wrap items-baseline gap-x-2.5">
        <span className="text-[1.0625rem] font-bold tracking-tight">{shortDate(date)}</span>
        <span className="t-meta">
          {weekday(date)} · {inDays(daysAway)}
        </span>
      </div>
      <span className="t-meta font-semibold tabular-nums">{count}</span>
    </div>
  );
}

export default function CalendarPage() {
  const [resultsOnly, setResultsOnly] = useState(true);
  const [index, setIndex] = useState(ALL_INDEX);
  const [mine, setMine] = useState(false);
  const indexes = useIndexes();
  const { data, error, loading, stale } = useApi<ResultsResponse>(
    `/results${qs({ days: 14, results_only: resultsOnly, index, mine })}`,
  );

  const meetingDays = groupBy(data?.meetings ?? [], (m) => m.meeting_date).map(
    ([date, list]) => [date, mergeMeetings(list)] as const,
  );
  const actionDays = groupBy<Action>(data?.corporate_actions ?? [], (c) => c.ex_date);

  return (
    <div className="space-y-8">
      <PageHeader
        title="Calendar"
        subtitle="The next 14 days. Companies must tell the exchange in advance when their board meets, and results days are when prices move most."
      >
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
        <div className={segmentWrap} role="group" aria-label="Which meetings">
          {[
            { v: true, label: "Results only" },
            { v: false, label: "All meetings" },
          ].map((o) => (
            <button
              key={o.label}
              type="button"
              aria-pressed={resultsOnly === o.v}
              onClick={() => setResultsOnly(o.v)}
              className={segmentBtn(resultsOnly === o.v)}
            >
              {o.label}
            </button>
          ))}
        </div>
        <MineToggle mine={mine} onChange={setMine} />
        <IndexPicker value={index} onChange={setIndex} options={indexes} />
        </div>
      </PageHeader>

      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={3} />}

      {data && (
        <div className={`grid gap-x-12 gap-y-10 transition-opacity lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] ${stale ? "opacity-50" : ""}`}>
          <section className="space-y-4">
            <SectionTitle>Board meetings</SectionTitle>
            {meetingDays.length === 0 && <Empty>No meetings in this period.</Empty>}
            {meetingDays.map(([date, list]) => (
              <Card key={date} className="overflow-hidden">
                <DayHeader date={date} daysAway={list[0].days_away} count={list.length} />
                <ul className="divide-y divide-line">
                  {list.map((m) => (
                    <li key={m.symbol} className="px-5 py-3.5">
                      <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
                        <Link href={`/stock/${encodeURIComponent(m.symbol)}`} className="text-base font-bold tracking-tight hover:text-accent-ink">
                          {m.symbol}
                        </Link>
                        {m.name !== m.symbol && <span className="t-name min-w-0 truncate">{m.name}</span>}
                        {m.is_results && <Chip>Results</Chip>}
                        {m.mcap_cr !== null && <span className="t-meta ml-auto font-semibold tabular-nums">{crore(m.mcap_cr)}</span>}
                      </div>
                      {m.expected_move && (
                        <p className="mt-1 text-[0.8125rem] text-ink-2">
                          Options price about <strong>±{m.expected_move.move_pct.toFixed(1)}%</strong> by {shortDate(m.expected_move.expiry)}
                          {m.expected_move.event_move_pct ? `, about ±${m.expected_move.event_move_pct.toFixed(1)}% of it for the results day` : ""}
                        </p>
                      )}
                      {m.last_results && m.last_results.ret_1d !== null && (
                        <p className="mt-1 text-[0.8125rem] text-ink-2">
                          Last results ({shortDate(m.last_results.filed_on)}): next session{" "}
                          <strong className={m.last_results.ret_1d >= 0 ? "text-up" : "text-down"}>{pct(m.last_results.ret_1d, 1)}</strong>
                          {m.last_results.mkt_1d !== null && ` against ${pct(m.last_results.mkt_1d, 1)} for the market`}
                          {m.last_results.ret_5d !== null && ` · five sessions ${pct(m.last_results.ret_5d, 1)}`}
                        </p>
                      )}
                      {(m.description ?? m.purpose) && (
                        <p className="t-meta mt-1.5 line-clamp-2 leading-relaxed">{m.description ?? m.purpose}</p>
                      )}
                    </li>
                  ))}
                </ul>
              </Card>
            ))}
          </section>

          <section className="space-y-4">
            <SectionTitle>Dividends, splits, bonuses</SectionTitle>
            <p className="t-meta">
              Listed by ex-date: buy before this date to receive it.
            </p>
            {actionDays.length === 0 && <Empty>None in this period.</Empty>}
            {actionDays.map(([date, list]) => (
              <Card key={date} className="overflow-hidden">
                <DayHeader date={date} daysAway={list[0].days_away} count={list.length} />
                <ul className="divide-y divide-line">
                  {list.map((c) => {
                    const { label, amount } = splitAmount(c.subject);
                    return (
                      <li key={`${c.symbol}-${c.subject}`} className="flex items-center gap-3 px-5 py-3">
                        <div className="min-w-0 flex-1">
                          <div className="flex min-w-0 items-baseline gap-2">
                            <Link
                              href={`/stock/${encodeURIComponent(c.symbol)}`}
                              className="shrink-0 text-[0.9375rem] font-bold tracking-tight hover:text-accent-ink"
                            >
                              {c.symbol}
                            </Link>
                            {c.name !== c.symbol && (
                              <span className="t-name min-w-0 truncate" title={c.name}>
                                {c.name}
                              </span>
                            )}
                          </div>
                          <div className="t-meta">{label}</div>
                        </div>
                        {amount && <span className="shrink-0 text-[0.9375rem] font-bold tabular-nums">{amount}</span>}
                      </li>
                    );
                  })}
                </ul>
              </Card>
            ))}
          </section>
        </div>
      )}
    </div>
  );
}
