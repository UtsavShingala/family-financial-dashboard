import Link from "next/link";
import { outletName } from "@/components/NewsStoryRow";
import { ArrowDownRight, ArrowUpRight } from "@/components/Icons";
import type { NewsSignal, SignalGroup } from "@/lib/types";

// A market signal read from the news: what moved, who that usually helps and hurts, and which of
// the family's stocks are in those groups. Neutral colours on purpose: green and red are kept
// for prices that actually moved, and this is a rule of thumb, not a price.

function Groups({ word, groups }: { word: string; groups: SignalGroup[] }) {
  if (!groups.length) return null;
  return (
    <div className="flex flex-wrap items-baseline gap-x-1.5 gap-y-1 text-sm">
      <span className="w-[6.5rem] shrink-0 font-semibold text-ink-2">{word}</span>
      <span className="min-w-0 flex-1 leading-relaxed text-ink">
        {groups.map((g, n) => (
          <span key={g.label}>
            {n > 0 && ", "}
            <span className="font-medium">{g.label}</span>
            {g.symbols.length > 0 && <span className="text-ink-3"> ({g.symbols.join(", ")})</span>}
          </span>
        ))}
      </span>
    </div>
  );
}

function Mine({ word, symbols }: { word: string; symbols: string[] }) {
  if (!symbols.length) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-sm">
      <span className="font-semibold text-accent-ink">{word}</span>
      {symbols.map((s) => (
        <Link
          key={s}
          href={`/stock/${encodeURIComponent(s)}`}
          className="rounded-md bg-surface px-1.5 py-0.5 text-xs font-bold text-accent-ink ring-1 ring-accent/30 hover:ring-accent"
        >
          {s}
        </Link>
      ))}
    </div>
  );
}

export function SignalCard({ s }: { s: NewsSignal }) {
  const Icon = s.direction === "up" ? ArrowUpRight : ArrowDownRight;
  const mine = s.held_helped.length + s.held_hurt.length > 0;
  return (
    <article className={`flex flex-col gap-3 rounded-2xl border bg-surface p-4 shadow-card ${mine ? "border-accent/50" : "border-line"}`}>
      <div className="flex items-start gap-2.5">
        <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-surface-2 text-ink">
          <Icon className="h-4 w-4" />
        </span>
        <div className="min-w-0">
          <h3 className="text-[0.9375rem] font-bold leading-snug">
            {s.possible && <span className="mr-1.5 rounded bg-surface-2 px-1.5 py-0.5 text-[0.6875rem] font-semibold uppercase tracking-wide text-ink-2">Possible</span>}
            {s.name}
          </h3>
          <p className="t-meta mt-0.5">{s.why}</p>
        </div>
      </div>

      <div className="space-y-1.5 border-t border-line pt-3">
        <Groups word="Usually helps" groups={s.helps} />
        <Groups word="Usually hurts" groups={s.hurts} />
        {s.whole_market && (
          <div className="flex gap-1.5 text-sm">
            <span className="w-[6.5rem] shrink-0 font-semibold text-ink-2">Whole market</span>
            <span>{s.whole_market === "helps" ? "usually lifted" : "usually weighed down"}</span>
          </div>
        )}
      </div>

      {mine && (
        <div className="space-y-1 rounded-xl bg-accent-wash px-3 py-2">
          <Mine word="Yours, usually helped:" symbols={s.held_helped} />
          <Mine word="Yours, usually hurt:" symbols={s.held_hurt} />
        </div>
      )}

      <div className="t-meta mt-auto border-t border-line pt-2.5">
        <a href={s.story.url} target="_blank" rel="noreferrer" className="line-clamp-1 font-medium text-ink-2 hover:text-accent-ink" title={s.story.title}>
          {s.story.title}
        </a>
        <div className="mt-0.5">
          {outletName(s.story.source)} · {s.headlines} headline{s.headlines === 1 ? "" : "s"}
          {s.mixed && " · some point the other way"}
        </div>
      </div>
    </article>
  );
}
