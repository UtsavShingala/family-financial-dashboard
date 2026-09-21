import Link from "next/link";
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

function ago(iso: string): string {
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 60) return `${Math.max(1, mins)} min ago`;
  if (mins < 24 * 60) return `${Math.round(mins / 60)} h ago`;
  return `${shortDate(iso)}, ${timeOf(iso)}`;
}

/** One headline: the words, who reported it and when, and a line of the story. Opens the outlet. */
export function NewsStoryRow({ s, withSummary = true }: { s: NewsStory; withSummary?: boolean }) {
  const others = [...new Set(s.also.map((a) => outletName(a.source)).filter((n) => n !== outletName(s.source)))];
  return (
    <li className="px-5 py-3.5">
      <a href={s.url} target="_blank" rel="noreferrer" className="text-[0.9375rem] font-semibold leading-snug text-ink hover:text-accent-ink">
        {s.title}
      </a>
      <div className="t-meta mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5">
        <span className={s.official ? "font-semibold text-accent-ink" : "font-medium text-ink-2"}>{outletName(s.source)}</span>
        <span>· {ago(s.published_at)}</span>
        <span>· {s.topic}</span>
        {others.length > 0 && <span>· also in {others.join(", ")}</span>}
        {s.symbol && (
          <Link href={`/stock/${encodeURIComponent(s.symbol)}`} className="font-semibold text-accent-ink hover:underline">
            · {s.symbol}
            {s.yours ? " (you hold it)" : ""}
          </Link>
        )}
      </div>
      {withSummary && s.summary && s.summary !== s.title && (
        <p className="mt-1 line-clamp-2 text-sm leading-relaxed text-ink-2">{s.summary}</p>
      )}
    </li>
  );
}
