import { AlertTriangle, Calendar, Info } from "@/components/Icons";
import type { SuggestedAction } from "@/lib/types";

// The label is a status: it always ships as icon + word, never as colour alone. Anything that
// asks for attention wears the amber wash; "Hold" stays neutral so the flagged rows stand out.
// Green and red are not used here: they belong to price direction only.
const STYLE = {
  watch_results: { box: "bg-accent-wash text-accent-ink", Icon: Calendar },
  trim: { box: "bg-warn-wash text-warn-ink", Icon: AlertTriangle },
  review: { box: "bg-warn-wash text-warn-ink", Icon: AlertTriangle },
  hard_to_exit: { box: "bg-warn-wash text-warn-ink", Icon: AlertTriangle },
  hold: { box: "border border-line bg-surface-2 text-ink-2", Icon: null },
} as const;

export function ActionChip({ action }: { action: SuggestedAction }) {
  const s = STYLE[action.code];
  return (
    <span className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-semibold ${s.box}`}>
      {s.Icon && <s.Icon className="h-3.5 w-3.5" />}
      {action.label}
    </span>
  );
}

/** The suggested action with the rule's own explanation and the facts that triggered it. */
export function ActionBlock({ action }: { action: SuggestedAction }) {
  return (
    <div className="rounded-xl border border-line bg-surface p-4 sm:p-5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <span className="t-overline">Suggested</span>
        <ActionChip action={action} />
      </div>
      <p className="mt-2.5 text-[0.9375rem] leading-relaxed text-ink">{action.why}</p>
      {action.reasons.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm leading-relaxed text-ink-2">
          {action.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
      {action.also && <p className="mt-2.5 text-sm font-semibold text-ink-2">{action.also}</p>}
      <p className="t-meta mt-3 flex items-start gap-2">
        <Info className="mt-0.5" />
        <span>
          This comes from fixed written rules about price and position size. It does not know the company&apos;s
          profits or debt, and it does not predict the price. Treat it as a prompt to look, not an instruction.
        </span>
      </p>
    </div>
  );
}
