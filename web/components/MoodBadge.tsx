import Link from "next/link";
import { pct } from "@/lib/format";
import type { MarketMood } from "@/lib/types";

const WORD: Record<MarketMood["label"], string> = { calm: "Calm", normal: "Normal", stormy: "Stormy" };

// a marker shape as well as a colour, so the label never rests on colour alone
const DOT: Record<MarketMood["label"], string> = {
  calm: "bg-up",
  normal: "bg-ink-3",
  stormy: "bg-warn-mark",
};

/** One line on the market's mood: how big its daily swings are now against every stretch on
 * record, and how far it is below its high. Context for every other number, not a call. */
export function MoodBadge({ mood, href }: { mood: MarketMood; href?: string }) {
  const bigger = mood.percentile;
  const line =
    mood.label === "stormy"
      ? `daily swings bigger than on ${bigger}% of the ${mood.sessions} sessions on record`
      : mood.label === "calm"
        ? `daily swings smaller than on ${100 - bigger}% of the ${mood.sessions} sessions on record`
        : "daily swings about as usual";
  const body = (
    <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-1 text-[0.9375rem] leading-snug">
      <span className="inline-flex items-center gap-2 font-semibold text-ink">
        <span className={`h-2.5 w-2.5 ${mood.label === "stormy" ? "rotate-45 rounded-[2px]" : "rounded-full"} ${DOT[mood.label]}`} aria-hidden />
        Market mood: {WORD[mood.label]}
      </span>
      <span className="text-ink-2">
        · {line} · at this pace, about ±{mood.swing_pct}% over a year ·{" "}
        {mood.below_high_pct > -0.5 ? "the Nifty fund is near its high" : `the Nifty fund is ${pct(mood.below_high_pct)} from its high`}
      </span>
    </span>
  );
  return href ? (
    <Link href={href} className="block rounded-xl border border-line bg-surface px-4 py-3 transition-colors hover:border-line-strong">
      {body}
    </Link>
  ) : (
    <div className="rounded-xl border border-line bg-surface px-4 py-3">{body}</div>
  );
}
