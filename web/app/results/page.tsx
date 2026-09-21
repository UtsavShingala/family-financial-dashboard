"use client";

import Link from "next/link";
import { useState } from "react";
import { CardSkeletons, Empty, ErrorNote } from "@/components/States";
import { Card, Chip, PageHeader, SectionTitle, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { crore, inDays, shortDate, weekday } from "@/lib/format";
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

/**
 * Pull the rupee amount out of NSE's wording so it can be emphasised and read the same way every
 * time: "Dividend - Re 0.25 Per Share", "Dividend - Rs 2 Per Sh" -> label "Dividend", "₹0.25 per share".
 */
function splitAmount(subject: string): { label: string; amount: string | null } {
  const m = subject.match(/^(.*?)\s*[-–]\s*R[se]s?\.?\s*([\d,]+(?:\.\d+)?)\s*(?:\/-)?\s*(?:per\s*(?:equity\s*)?(?:share|sh)\.?)?\s*$/i);
  if (!m) return { label: subject, amount: null };
  const value = Number(m[2].replace(/,/g, ""));
  return { label: m[1].trim() || "Dividend", amount: `₹${value.toLocaleString("en-IN", { maximumFractionDigits: 2 })} per share` };
}

export default function CalendarPage() {
  const [resultsOnly, setResultsOnly] = useState(true);
  const { data, error, loading, stale } = useApi<ResultsResponse>(
    `/results${qs({ days: 14, results_only: resultsOnly })}`,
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
                        <span className="t-name min-w-0 truncate">{m.name}</span>
                        {m.is_results && <Chip>Results</Chip>}
                        {m.mcap_cr !== null && <span className="t-meta ml-auto font-semibold tabular-nums">{crore(m.mcap_cr)}</span>}
                      </div>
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
                            <span className="t-name min-w-0 truncate" title={c.name}>
                              {c.name}
                            </span>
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
