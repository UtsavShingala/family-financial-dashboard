"use client";

import { controlClass, segmentBtn, segmentWrap } from "@/components/ui";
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
    <div className="flex flex-wrap items-center gap-3">
      <select value={type} onChange={(e) => onType(e.target.value)} aria-label="Event type" className={controlClass}>
        <option value="">All event types</option>
        {Object.entries(EVENT_LABELS).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </select>

      <div className={segmentWrap} role="group" aria-label="Which stocks">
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
            className={segmentBtn(mainboard === o.v)}
          >
            {o.label}
          </button>
        ))}
      </div>
      {children}
    </div>
  );
}
