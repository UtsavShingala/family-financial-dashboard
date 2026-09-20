"use client";

import { useState } from "react";
import { EventCard } from "@/components/EventCard";
import { EventFilters } from "@/components/EventFilters";
import { Empty, ErrorNote, Honesty, Loading } from "@/components/States";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { isoDay, shortDate } from "@/lib/format";
import type { EventsResponse } from "@/lib/types";

function shift(day: string, by: number): string {
  const d = new Date(`${day}T00:00:00`);
  d.setDate(d.getDate() + by);
  return isoDay(d);
}

export default function TodayPage() {
  const today = isoDay(new Date());
  const [day, setDay] = useState(today);
  const [type, setType] = useState("");
  const [mainboard, setMainboard] = useState(true);
  const { data, error, loading } = useApi<EventsResponse>(
    `/today${qs({ day, type, mainboard })}`,
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">
            {day === today ? "Today" : shortDate(day)}: filings that matter
          </h1>
          <p className="text-sm text-zinc-500">
            Ranked by how big the event is for that company, not by the rupee amount.
          </p>
        </div>
        <div className="flex items-center gap-1 text-sm">
          <button
            onClick={() => setDay(shift(day, -1))}
            className="rounded-md border border-zinc-300 px-2 py-1.5 hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-800"
            aria-label="Previous day"
          >
            ←
          </button>
          <input
            type="date"
            value={day}
            max={today}
            onChange={(e) => e.target.value && setDay(e.target.value)}
            className="rounded-md border border-zinc-300 bg-white px-2 py-1.5 dark:border-zinc-700 dark:bg-zinc-900"
          />
          <button
            onClick={() => setDay(shift(day, 1))}
            disabled={day >= today}
            className="rounded-md border border-zinc-300 px-2 py-1.5 hover:bg-zinc-100 disabled:opacity-40 dark:border-zinc-700 dark:hover:bg-zinc-800"
            aria-label="Next day"
          >
            →
          </button>
        </div>
      </div>

      <EventFilters type={type} onType={setType} mainboard={mainboard} onMainboard={setMainboard} />

      {loading && <Loading what="Loading filings" />}
      {error && <ErrorNote message={error} />}
      {data && data.events.length === 0 && (
        <Empty>No filings of this kind on {shortDate(day)}. Try another day or turn the filter off.</Empty>
      )}
      {data && data.events.length > 0 && (
        <>
          <p className="text-xs text-zinc-500">{data.count} filings</p>
          <div className="space-y-3">
            {data.events.map((e) => (
              <EventCard key={e.id} e={e} />
            ))}
          </div>
        </>
      )}
      <Honesty />
    </div>
  );
}
