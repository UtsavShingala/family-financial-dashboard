"use client";

import Link from "next/link";
import { useState } from "react";
import { Empty, ErrorNote, Loading } from "@/components/States";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { crore, shortDate } from "@/lib/format";
import type { ResultsResponse } from "@/lib/types";

const box = "rounded-lg border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900";

function when(days: number): string {
  if (days === 0) return "today";
  if (days === 1) return "tomorrow";
  return `in ${days} days`;
}

export default function CalendarPage() {
  const [resultsOnly, setResultsOnly] = useState(true);
  const { data, error, loading } = useApi<ResultsResponse>(
    `/results${qs({ days: 14, results_only: resultsOnly })}`,
  );

  // group meetings by date, keeping the API's order (largest companies first within a day)
  const byDate = new Map<string, ResultsResponse["meetings"]>();
  for (const m of data?.meetings ?? []) {
    byDate.set(m.meeting_date, [...(byDate.get(m.meeting_date) ?? []), m]);
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold">Calendar: next 14 days</h1>
        <p className="text-sm text-zinc-500">
          Companies must tell the exchange in advance when their board meets. Results days are when
          prices move most.
        </p>
      </div>
      <label className="flex items-center gap-2 text-sm text-zinc-600 dark:text-zinc-300">
        <input
          type="checkbox"
          checked={resultsOnly}
          onChange={(e) => setResultsOnly(e.target.checked)}
          className="h-4 w-4"
        />
        Only meetings about financial results
      </label>

      {loading && <Loading what="Loading the calendar" />}
      {error && <ErrorNote message={error} />}

      {data && (
        <div className="grid gap-8 lg:grid-cols-2">
          <section className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">Board meetings</h2>
            {byDate.size === 0 && <Empty>None in this period.</Empty>}
            {[...byDate.entries()].map(([date, list]) => (
              <div key={date} className={box}>
                <div className="border-b border-zinc-200 px-4 py-2 text-sm font-medium dark:border-zinc-800">
                  {shortDate(date)} <span className="text-zinc-500">· {when(list[0].days_away)}</span>
                </div>
                <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
                  {list.map((m) => (
                    <li key={`${m.symbol}-${m.purpose}`} className="px-4 py-2 text-sm">
                      <Link href={`/stock/${encodeURIComponent(m.symbol)}`} className="font-medium hover:underline">
                        {m.symbol}
                      </Link>{" "}
                      <span className="text-zinc-500">
                        {m.name}
                        {m.mcap_cr ? ` · ${crore(m.mcap_cr)}` : ""}
                      </span>
                      <div className="text-xs text-zinc-500">{m.description ?? m.purpose}</div>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </section>

          <section className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">
              Dividends, splits, bonuses (ex-date)
            </h2>
            {data.corporate_actions.length === 0 ? (
              <Empty>None in this period.</Empty>
            ) : (
              <div className={box}>
                <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
                  {data.corporate_actions.map((c) => (
                    <li key={`${c.symbol}-${c.ex_date}-${c.subject}`} className="px-4 py-2 text-sm">
                      <span className="font-medium">{shortDate(c.ex_date)}</span>{" "}
                      <Link href={`/stock/${encodeURIComponent(c.symbol)}`} className="hover:underline">
                        {c.symbol}
                      </Link>
                      <span className="text-zinc-500"> · {c.subject}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
