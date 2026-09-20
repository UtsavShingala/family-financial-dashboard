"use client";

import { useState } from "react";
import { EventFilters } from "@/components/EventFilters";
import { EventList } from "@/components/EventList";
import { ChevronLeft, ChevronRight } from "@/components/Icons";
import { controlClass, PageHeader } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { isoDay, longDate } from "@/lib/format";
import type { EventsResponse } from "@/lib/types";

function shift(day: string, by: number): string {
  const d = new Date(`${day}T00:00:00`);
  d.setDate(d.getDate() + by);
  return isoDay(d);
}

const stepBtn =
  "grid h-10 w-10 place-items-center rounded-lg border border-line bg-surface text-ink-2 transition-colors hover:border-line-strong hover:text-ink disabled:opacity-40";

export default function TodayPage() {
  const today = isoDay(new Date());
  const [day, setDay] = useState(today);
  const [type, setType] = useState("");
  const [mainboard, setMainboard] = useState(true);
  const state = useApi<EventsResponse>(`/today${qs({ day, type, mainboard })}`);

  return (
    <div className="space-y-8">
      <PageHeader
        title={day === today ? "Today" : longDate(day)}
        subtitle={
          day === today
            ? `${longDate(day)} · what companies told the exchange, ranked by how much it matters to them`
            : "What companies told the exchange that day, ranked by how much it matters to them"
        }
      >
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
          <button
            onClick={() => setDay(shift(day, 1))}
            disabled={day >= today}
            className={stepBtn}
            aria-label="Next day"
          >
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
      </PageHeader>

      <EventFilters type={type} onType={setType} mainboard={mainboard} onMainboard={setMainboard} />

      <EventList
        state={state}
        emptyText="No filings of this kind on this day. Try another day, another event type, or include all stocks."
      />
    </div>
  );
}
