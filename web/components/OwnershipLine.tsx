import { shortDate } from "@/lib/format";
import type { Ownership } from "@/lib/types";

// Who owns the company, and what they did with it last quarter. The change is the point: a
// promoter selling down their own company is one of the few warnings that has nothing to do
// with the price.

export function OwnershipLine({ o }: { o: Ownership }) {
  if (o.promoter_pct === null) return null;
  const move = o.promoter_prev_pct === null ? null : o.promoter_pct - o.promoter_prev_pct;
  const word = move === null ? null : move > 0.05 ? "bought more" : move < -0.05 ? "sold some" : "held steady";
  return (
    <div className="mt-3 flex flex-wrap items-baseline gap-x-4 gap-y-1 border-t border-line pt-3">
      <span className="t-overline">Who owns it</span>
      <span className="text-[0.8125rem]">
        <span className="font-bold tabular-nums">{o.promoter_pct.toFixed(1)}%</span> promoters
        {o.public_pct !== null && (
          <span className="text-ink-2">
            {" · "}
            <span className="font-bold tabular-nums">{o.public_pct.toFixed(1)}%</span> everyone else
          </span>
        )}
      </span>
      {word && (
        <span className={`text-[0.8125rem] ${move! <= -2 ? "font-semibold text-warn-ink" : "text-ink-2"}`}>
          promoters {word}
          {move !== null && Math.abs(move) >= 0.05 && ` (${move > 0 ? "+" : "−"}${Math.abs(move).toFixed(1)} points)`}
          {o.prev_as_of && ` since ${shortDate(o.prev_as_of)}`}
        </span>
      )}
      <span className="t-meta">filed for {shortDate(o.as_of)}</span>
    </div>
  );
}
