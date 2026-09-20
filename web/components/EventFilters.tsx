"use client";

import { EVENT_LABELS } from "@/lib/format";

export function EventFilters({
  type,
  onType,
  mainboard,
  onMainboard,
}: {
  type: string;
  onType: (t: string) => void;
  mainboard: boolean;
  onMainboard: (v: boolean) => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      <select
        value={type}
        onChange={(e) => onType(e.target.value)}
        aria-label="Event type"
        className="rounded-md border border-zinc-300 bg-white px-2 py-1.5 dark:border-zinc-700 dark:bg-zinc-900"
      >
        <option value="">All event types</option>
        {Object.entries(EVENT_LABELS).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </select>
      <label className="flex items-center gap-2 text-zinc-600 dark:text-zinc-300">
        <input
          type="checkbox"
          checked={mainboard}
          onChange={(e) => onMainboard(e.target.checked)}
          className="h-4 w-4"
        />
        Hide SME and thinly traded stocks
      </label>
    </div>
  );
}
