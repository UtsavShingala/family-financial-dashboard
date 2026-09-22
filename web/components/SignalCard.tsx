import Link from "next/link";
import { ArrowDownRight, ArrowUpRight } from "@/components/Icons";
import { outletName } from "@/components/NewsStoryRow";
import type { NewsSignal, SignalGroup } from "@/lib/types";

// A market signal read from the news: what moved, who that usually helps and hurts, and which of
// the family's stocks are in those groups. Neutral colours on purpose: green and red are kept
// for prices that actually moved, and this is a rule of thumb, not a price.
//
// Every card is the same shape — heading, one line of why, helped / hurt, yours, source — so a
// row of them can be read across rather than one at a time.

const MAX_SYMBOLS = 8;

function Side({ word, groups }: { word: "Helps" | "Hurts"; groups: SignalGroup[] }) {
  if (!groups.length) return null;
  const helps = word === "Helps";
  return (
    <div className="flex gap-2.5">
      <span
        className={`mt-px grid h-[1.125rem] w-[1.125rem] shrink-0 place-items-center rounded text-[0.6875rem] font-bold ${
          helps ? "bg-accent-wash text-accent-ink" : "bg-warn-wash text-warn-ink"
        }`}
        aria-hidden
      >
        {helps ? "+" : "−"}
      </span>
      <p className="min-w-0 text-[0.8125rem] leading-snug">
        <span className="sr-only">{helps ? "Usually helps" : "Usually hurts"}: </span>
        {groups.map((g, n) => (
          <span key={g.label}>
            {n > 0 && <span className="text-ink-3">, </span>}
            <span className="font-semibold">{g.label}</span>
            {g.symbols.length > 0 && (
              <span className="text-ink-3"> ({g.symbols.slice(0, 3).join(", ")}{g.symbols.length > 3 ? "…" : ""})</span>
            )}
          </span>
        ))}
      </p>
    </div>
  );
}

function Yours({ word, symbols }: { word: string; symbols: string[] }) {
  if (!symbols.length) return null;
  const shown = symbols.slice(0, MAX_SYMBOLS);
  return (
    <div className="flex flex-wrap items-center gap-1">
      <span className="mr-0.5 text-[0.6875rem] font-bold uppercase tracking-wide text-accent-ink">{word}</span>
      {shown.map((s) => (
        <Link
          key={s}
          href={`/stock/${encodeURIComponent(s)}`}
          className="rounded bg-surface px-1.5 py-px text-[0.6875rem] font-bold text-accent-ink ring-1 ring-accent/25 hover:ring-accent"
        >
          {s}
        </Link>
      ))}
      {symbols.length > shown.length && (
        <span className="text-[0.6875rem] font-semibold text-accent-ink" title={symbols.join(", ")}>
          +{symbols.length - shown.length}
        </span>
      )}
    </div>
  );
}

export function SignalCard({ s }: { s: NewsSignal }) {
  const up = s.direction === "up";
  const Icon = up ? ArrowUpRight : ArrowDownRight;
  const mine = s.held_helped.length + s.held_hurt.length > 0;
  return (
    <article
      className={`flex h-full flex-col rounded-2xl border bg-surface shadow-card ${mine ? "border-accent/45" : "border-line"}`}
    >
      <div className="flex items-start gap-2.5 p-4 pb-3">
        <span className="mt-px grid h-6 w-6 shrink-0 place-items-center rounded-lg bg-surface-2 text-ink-2" aria-hidden>
          <Icon className="h-3.5 w-3.5" />
        </span>
        <div className="min-w-0">
          <h3 className="text-[0.9375rem] font-bold leading-snug">{s.name}</h3>
          <p className="t-meta mt-1 leading-snug">{s.why}</p>
        </div>
        {s.possible && (
          <span
            className="ml-auto shrink-0 rounded bg-surface-2 px-1.5 py-0.5 text-[0.625rem] font-bold uppercase tracking-wide text-ink-2"
            title="The headlines only expect this; it has not happened yet"
          >
            Possible
          </span>
        )}
      </div>

      <div className="space-y-2 border-t border-line px-4 py-3">
        <Side word="Helps" groups={s.helps} />
        <Side word="Hurts" groups={s.hurts} />
        {s.whole_market && (
          <p className="text-[0.8125rem] font-semibold text-ink-2">
            The whole market is usually {s.whole_market === "helps" ? "lifted" : "weighed down"}
          </p>
        )}
      </div>

      {mine && (
        <div className="mx-4 mb-3 space-y-1 rounded-xl bg-accent-wash px-2.5 py-2">
          <Yours word="Yours, helped" symbols={s.held_helped} />
          <Yours word="Yours, hurt" symbols={s.held_hurt} />
        </div>
      )}

      <div className="mt-auto border-t border-line px-4 py-2.5">
        <a
          href={s.story.url}
          target="_blank"
          rel="noreferrer"
          className="line-clamp-1 text-[0.8125rem] font-medium text-ink-2 hover:text-accent-ink"
          title={s.story.title}
        >
          {s.story.title}
        </a>
        <div className="t-meta mt-0.5">
          {outletName(s.story.source)} · {s.headlines} headline{s.headlines === 1 ? "" : "s"}
          {s.mixed && " · some point the other way"}
        </div>
      </div>
    </article>
  );
}
