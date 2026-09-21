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

/**
 * One headline, scannable: the words, then one short line of who and when, the sectors it
 * touches, any market signal it carries, and whether it concerns something the family holds.
 */
export function NewsStoryRow({ s, withSummary = false }: { s: NewsStory; withSummary?: boolean }) {
  const others = [...new Set(s.also.map((a) => outletName(a.source)).filter((n) => n !== outletName(s.source)))];
  return (
    <li className="px-4 py-3 sm:px-5">
      <a href={s.url} target="_blank" rel="noreferrer" className="line-clamp-2 text-[0.9375rem] font-semibold leading-snug text-ink hover:text-accent-ink">
        {s.title}
      </a>
      <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-3">
        <span className={s.official ? "font-bold text-accent-ink" : "font-semibold text-ink-2"}>{outletName(s.source)}</span>
        <span>{ago(s.published_at)}</span>
        {others.length > 0 && <span title={`Also reported by ${others.join(", ")}`}>+{others.length} more</span>}
        {s.signals.map((g) => (
          <span key={g.id} className={`${tag} inline-flex items-center gap-0.5`}>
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
          <Link href={`/stock/${encodeURIComponent(s.symbol)}`} className="rounded bg-accent-wash px-1.5 py-px text-[0.6875rem] font-bold text-accent-ink">
            {s.symbol}
            {s.yours ? " · yours" : ""}
          </Link>
        )}
        {!s.yours && s.held_in_sectors.length > 0 && (
          <span className="rounded bg-accent-wash px-1.5 py-px text-[0.6875rem] font-semibold text-accent-ink" title={`You hold ${s.held_in_sectors.join(", ")} in this sector`}>
            your sector: {s.held_in_sectors.join(", ")}
          </span>
        )}
      </div>
      {withSummary && s.summary && s.summary !== s.title && <p className="mt-1.5 line-clamp-2 text-sm leading-relaxed text-ink-2">{s.summary}</p>}
    </li>
  );
}
