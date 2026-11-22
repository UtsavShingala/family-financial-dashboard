import { AlertTriangle, Info } from "@/components/Icons";
import { RuleRecordNote } from "@/components/RuleRecord";
import type { Observation } from "@/lib/types";

// Tone is a status, so it never travels as colour alone: each line carries an icon and a word.
// "Good" deliberately does not use the price-up green, which is reserved for price direction.
const TONE = {
  caution: { word: "Look at", box: "bg-warn-wash text-warn-ink", Icon: AlertTriangle },
  good: { word: "Fine", box: "bg-accent-wash text-accent-ink", Icon: Check },
  info: { word: "Note", box: "bg-surface text-ink-2 border border-line", Icon: Info },
} as const;

function Check({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="16"
      height="16"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      className={`shrink-0 ${className}`}
    >
      <path d="m5 12.5 4.5 4.5L19 7.5" />
    </svg>
  );
}

/** The health check for one holding: facts with their numbers, cautions first. Not advice. */
export function HealthList({ items }: { items: Observation[] }) {
  return (
    <div>
      <div className="t-overline">Health check</div>
      {items.length === 0 ? (
        <p className="t-meta mt-2">Nothing stands out right now.</p>
      ) : (
        <ul className="mt-2.5 space-y-2">
          {items.map((o, n) => {
            const t = TONE[o.tone];
            return (
              <li key={`${o.code}-${n}`} className="flex items-start gap-3">
                <span className={`mt-0.5 inline-flex w-[5.25rem] shrink-0 items-center gap-1 rounded-md px-2 py-0.5 text-xs font-semibold ${t.box}`}>
                  <t.Icon className="h-3.5 w-3.5" />
                  {t.word}
                </span>
                <span className="min-w-0">
                  <span className="text-[0.9375rem] leading-relaxed text-ink">{o.text}</span>
                  <RuleRecordNote code={o.code} />
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
