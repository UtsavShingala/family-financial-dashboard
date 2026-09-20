"use client";

import { useState } from "react";
import { EventFilters } from "@/components/EventFilters";
import { EventList } from "@/components/EventList";
import { controlClass, PageHeader } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { shortDate } from "@/lib/format";
import type { EventsResponse } from "@/lib/types";

export default function WeekPage() {
  const [days, setDays] = useState(7);
  const [type, setType] = useState("");
  const [mainboard, setMainboard] = useState(true);
  const state = useApi<EventsResponse>(`/week${qs({ days, type, mainboard, limit: 40 })}`);
  const { data } = state;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Worth a look"
        subtitle={
          <>
            The most material filings of the last {days} days
            {data?.from && data.to && ` · ${shortDate(data.from)} to ${shortDate(data.to)}`}
          </>
        }
      />

      <EventFilters type={type} onType={setType} mainboard={mainboard} onMainboard={setMainboard}>
        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          aria-label="Period"
          className={controlClass}
        >
          <option value={3}>Last 3 days</option>
          <option value={7}>Last 7 days</option>
          <option value={14}>Last 14 days</option>
          <option value={30}>Last 30 days</option>
        </select>
      </EventFilters>

      <EventList state={state} showDate emptyText="Nothing of this kind in this period." />
    </div>
  );
}
