"use client";

import { controlClass } from "@/components/ui";
import { EVENT_LABELS } from "@/lib/format";

/** One filter row above everything it scopes. */
export function EventFilters({
  type,
  onType,
  mainboard,
  onMainboard,
  children,
}: {
  type: string;
  onType: (t: string) => void;
  mainboard: boolean;
  onMainboard: (v: boolean) => void;
  children?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm">
      <select
        value={type}
        onChange={(e) => onType(e.target.value)}
        aria-label="Event type"
        className={controlClass}
      >
        <option value="">All event types</option>
        {Object.entries(EVENT_LABELS).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </select>

      <div className="inline-flex h-9 rounded-lg border border-line bg-surface p-0.5" role="group" aria-label="Which stocks">
        {[
          { v: true, label: "Main board", title: "Hide SME and thinly traded stocks" },
          { v: false, label: "All stocks", title: "Include SME and thinly traded stocks" },
        ].map((o) => (
          <button
            key={o.label}
            type="button"
            title={o.title}
            aria-pressed={mainboard === o.v}
            onClick={() => onMainboard(o.v)}
            className={`rounded-md px-3 text-sm transition-colors ${
              mainboard === o.v ? "bg-surface-2 font-medium text-ink" : "text-ink-3 hover:text-ink"
            }`}
          >
            {o.label}
          </button>
        ))}
      </div>
      {children}
    </div>
  );
}
