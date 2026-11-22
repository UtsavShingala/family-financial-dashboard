"use client";

import { segmentBtn, segmentWrap } from "@/components/ui";

/** Every company, or only the ones the family holds. Combines with the index filter. */
export function MineToggle({ mine, onChange }: { mine: boolean; onChange: (mine: boolean) => void }) {
  return (
    <div className={segmentWrap} role="group" aria-label="Which companies">
      {[
        { v: false, label: "All companies" },
        { v: true, label: "My stocks" },
      ].map((o) => (
        <button key={o.label} type="button" aria-pressed={mine === o.v} onClick={() => onChange(o.v)} className={segmentBtn(mine === o.v)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}
