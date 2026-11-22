"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { EventFilters } from "@/components/EventFilters";
import { ALL_INDEX, IndexPicker, useIndexes } from "@/components/IndexPicker";
import { MineToggle } from "@/components/MineToggle";
import { EventList } from "@/components/EventList";
import { ChevronLeft, ChevronRight } from "@/components/Icons";
import { Loading } from "@/components/States";
import { PageHeader, controlClass, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { isoDay, longDate, shortDate } from "@/lib/format";
import type { EventsResponse } from "@/lib/types";

// One page for what used to be two ("Today" and "Worth a look"): the same ranked filings, over
// one day or over the last 7 or 30 days. /week redirects here with ?range=7.

type Range = "1" | "7" | "30";
const RANGES: { v: Range; label: string }[] = [
  { v: "1", label: "One day" },
  { v: "7", label: "Last 7 days" },
  { v: "30", label: "Last 30 days" },
];

function shift(day: string, by: number): string {
  const d = new Date(`${day}T00:00:00`);
  d.setDate(d.getDate() + by);
  return isoDay(d);
}

const stepBtn =
  "grid h-10 w-10 place-items-center rounded-lg border border-line bg-surface text-ink-2 transition-colors hover:border-line-strong hover:text-ink disabled:opacity-40";

function Filings() {
  const asked = useSearchParams().get("range");
  const today = isoDay(new Date());
  const [range, setRange] = useState<Range>(asked === "7" || asked === "30" ? asked : "1");
  const [day, setDay] = useState(today);
  const [type, setType] = useState("");
  const [mainboard, setMainboard] = useState(true);
  const [index, setIndex] = useState(ALL_INDEX);
  const [mine, setMine] = useState(false);
  const indexes = useIndexes();
  // with "My stocks" on, a holding listed on the SME board must not be filtered away
  const board = mine ? false : mainboard;
  const path =
    range === "1"
      ? `/today${qs({ day, type, mainboard: board, index, mine })}`
      : `/week${qs({ days: Number(range), type, mainboard: board, limit: 60, index, mine })}`;
  const state = useApi<EventsResponse>(path);
  const { data } = state;

  const title = range === "1" ? (day === today ? "Today's filings" : longDate(day)) : `Last ${range} days`;
  const subtitle =
    range === "1"
      ? "What companies told the exchange that day, ranked by how much it matters to them"
      : `The most material filings${data?.from && data.to ? ` from ${shortDate(data.from)} to ${shortDate(data.to)}` : ""}, ranked by how much each matters to its company`;

  return (
    <div className="space-y-8">
      <PageHeader title={title} subtitle={subtitle}>
        {range === "1" && (
          <div className="flex items-center gap-2">
            <button onClick={() => setDay(shift(day, -1))} className={stepBtn} aria-label="Previous day">
              <ChevronLeft />
            </button>
            <input
              type="date"
              value={day}
              max={today}
              onChange={(e) => e.target.value && setDay(e.target.value)}
              aria-label="Pick a day"
              className={controlClass}
            />
            <button onClick={() => setDay(shift(day, 1))} disabled={day >= today} className={stepBtn} aria-label="Next day">
              <ChevronRight />
            </button>
            {day !== today && (
              <button
                onClick={() => setDay(today)}
                className="ml-1 h-10 rounded-lg px-3.5 text-[0.9375rem] font-semibold text-accent-ink hover:bg-accent-wash"
              >
                Today
              </button>
            )}
          </div>
        )}
      </PageHeader>

      <EventFilters type={type} onType={setType} mainboard={mainboard} onMainboard={setMainboard}>
        <div className={segmentWrap} role="group" aria-label="Period">
          {RANGES.map((r) => (
            <button key={r.v} type="button" aria-pressed={range === r.v} onClick={() => setRange(r.v)} className={segmentBtn(range === r.v)}>
              {r.label}
            </button>
          ))}
        </div>
        <MineToggle mine={mine} onChange={setMine} />
        <IndexPicker value={index} onChange={setIndex} options={indexes} />
      </EventFilters>

      <EventList
        state={state}
        showDate={range !== "1"}
        emptyText={
          range === "1"
            ? "No filings of this kind on this day. Try another day, another event type, or include all stocks."
            : "Nothing of this kind in this period."
        }
      />
    </div>
  );
}

export default function FilingsPage() {
  // useSearchParams must sit under a Suspense boundary (Next.js docs: use-search-params)
  return (
    <Suspense fallback={<Loading what="Loading filings" />}>
      <Filings />
    </Suspense>
  );
}
