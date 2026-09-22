import Link from "next/link";
import { ArrowDownRight, ArrowUpRight } from "@/components/Icons";
import { shortDate, timeOf } from "@/lib/format";
import type { NewsStory } from "@/lib/types";

// Outlet names as people know them, not as the feeds are keyed.
const OUTLET: Record<string, string> = {
  rbi: "RBI",
  sebi: "SEBI",
  "et-economy": "Economic Times",
  "et-world": "Economic Times",
  "et-markets": "Economic Times",
  "business-standard-economy": "Business Standard",
  "business-standard-markets": "Business Standard",
  "livemint-economy": "Mint",
  "livemint-politics": "Mint",
  "livemint-news": "Mint",
  "livemint-markets": "Mint",
  "businessline-economy": "BusinessLine",
};

export const outletName = (key: string) => OUTLET[key] ?? key;

export function ago(iso: string): string {
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 60) return `${Math.max(1, mins)} min ago`;
  if (mins < 24 * 60) return `${Math.round(mins / 60)} h ago`;
  return `${shortDate(iso)}, ${timeOf(iso)}`;
}

const tag = "rounded bg-surface-2 px-1.5 py-px text-[0.6875rem] font-semibold text-ink-2";
const mineTag = "rounded bg-accent-wash px-1.5 py-px text-[0.6875rem] font-bold text-accent-ink";

/**
 * One headline, scannable: the words, then one short line of who and when, the sectors it
 * touches, any market signal it carries, and whether it concerns something the family holds.
 *
 * A story that touches the family's stocks wears an accent stripe down its left edge, so the
 * ones that matter to this house are findable without reading every line.
 */
export function NewsStoryRow({
  s,
  withSummary = false,
  rank,
}: {
  s: NewsStory;
  withSummary?: boolean;
  rank?: number;
}) {
  const others = [...new Set(s.also.map((a) => outletName(a.source)).filter((n) => n !== outletName(s.source)))];
  const mine = s.yours || s.held_in_sectors.length > 0;
  return (
    <li className={`flex gap-3 px-4 py-2.5 sm:px-5 ${mine ? "border-l-2 border-accent/60 pl-3 sm:pl-4" : ""}`}>
      {rank !== undefined && <span className="t-meta w-4 shrink-0 pt-0.5 text-right tabular-nums">{rank}</span>}
      <div className="min-w-0 flex-1">
        <a
          href={s.url}
          target="_blank"
          rel="noreferrer"
          className="line-clamp-2 text-[0.9375rem] font-semibold leading-snug text-ink hover:text-accent-ink"
        >
          {s.title}
        </a>
        <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[0.6875rem] text-ink-3">
          <span className={s.official ? "font-bold text-accent-ink" : "font-semibold text-ink-2"}>
            {outletName(s.source)}
          </span>
          <span>{ago(s.published_at)}</span>
          {others.length > 0 && <span title={`Also reported by ${others.join(", ")}`}>+{others.length} more</span>}
          {s.signals.map((g) => (
            <span key={g.id} className={`${tag} inline-flex items-center gap-0.5`} title="A market signal in this headline">
              {g.direction === "up" ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
              {g.possible ? "Possible: " : ""}
              {g.name.replace(/^The /, "")}
            </span>
          ))}
          {s.sectors.slice(0, 2).map((x) => (
            <span key={x} className={tag}>
              {x}
            </span>
          ))}
          {s.symbol && (
            <Link href={`/stock/${encodeURIComponent(s.symbol)}`} className={mineTag}>
              {s.symbol}
              {s.yours ? " · yours" : ""}
            </Link>
          )}
          {!s.yours && s.held_in_sectors.length > 0 && (
            <span className={mineTag} title={`You hold ${s.held_in_sectors.join(", ")} in this sector`}>
              {s.held_in_sectors.length === 1
                ? `yours: ${s.held_in_sectors[0]}`
                : `${s.held_in_sectors.length} of yours in this sector`}
            </span>
          )}
        </div>
        {withSummary && s.summary && s.summary !== s.title && (
          <p className="mt-1 line-clamp-2 text-[0.8125rem] leading-snug text-ink-2">{s.summary}</p>
        )}
      </div>
    </li>
  );
}

/** Headlines split into days, so a long list reads as "today" and "before that". */
export function byDay(stories: NewsStory[]): { key: string; label: string; rows: NewsStory[] }[] {
  const today = new Date().toDateString();
  const yesterday = new Date(Date.now() - 86400000).toDateString();
  const out = new Map<string, NewsStory[]>();
  for (const s of stories) {
    const key = new Date(s.published_at).toDateString();
    out.set(key, [...(out.get(key) ?? []), s]);
  }
  return [...out.entries()].map(([key, rows]) => ({
    key,
    label: key === today ? "Today" : key === yesterday ? "Yesterday" : shortDate(rows[0].published_at),
    rows,
  }));
}
