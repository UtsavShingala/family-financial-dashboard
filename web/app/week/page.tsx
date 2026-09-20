"use client";

import { useState } from "react";
import { EventCard } from "@/components/EventCard";
import { EventFilters } from "@/components/EventFilters";
import { Empty, ErrorNote, Honesty, Loading } from "@/components/States";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { shortDate } from "@/lib/format";
import type { EventsResponse } from "@/lib/types";

export default function WeekPage() {
  const [days, setDays] = useState(7);
  const [type, setType] = useState("");
  const [mainboard, setMainboard] = useState(true);
  const { data, error, loading } = useApi<EventsResponse>(
    `/week${qs({ days, type, mainboard, limit: 40 })}`,
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Worth a look</h1>
          <p className="text-sm text-zinc-500">
            The most material filings of the last {days} days
            {data?.from && data.to && ` (${shortDate(data.from)} to ${shortDate(data.to)})`}.
          </p>
        </div>
        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          aria-label="Period"
          className="rounded-md border border-zinc-300 bg-white px-2 py-1.5 text-sm dark:border-zinc-700 dark:bg-zinc-900"
        >
          <option value={3}>Last 3 days</option>
          <option value={7}>Last 7 days</option>
          <option value={14}>Last 14 days</option>
          <option value={30}>Last 30 days</option>
        </select>
      </div>

      <EventFilters type={type} onType={setType} mainboard={mainboard} onMainboard={setMainboard} />

      {loading && <Loading what="Loading the list" />}
      {error && <ErrorNote message={error} />}
      {data && data.events.length === 0 && <Empty>Nothing in this period.</Empty>}
      {data && data.events.length > 0 && (
        <div className="space-y-3">
          {data.events.map((e) => (
            <EventCard key={e.id} e={e} showDate />
          ))}
        </div>
      )}
      <Honesty />
    </div>
  );
}
