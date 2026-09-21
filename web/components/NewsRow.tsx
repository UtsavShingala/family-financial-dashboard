import Link from "next/link";
import { CompanyAvatar } from "@/components/CompanyAvatar";
import { ArrowDownRight, ArrowUpRight } from "@/components/Icons";
import { eventLabel, pct, shortDate, timeOf } from "@/lib/format";
import type { FilingEvent } from "@/lib/types";

/**
 * One filing as a single readable line: who, when, and what happened in plain words. The full
 * card (meter, evidence, precedent) lives on the Filings page; Home only needs the news.
 */
export function NewsRow({ e }: { e: FilingEvent }) {
  const m = e.moved;
  const up = m ? m.stock_pct > 0 : false;
  const flat = m ? Math.abs(m.stock_pct) < 0.5 : true;
  return (
    <li className="flex gap-3 px-5 py-3.5">
      <CompanyAvatar name={e.name} symbol={e.symbol} size="sm" />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
          {e.symbol ? (
            <Link href={`/stock/${encodeURIComponent(e.symbol)}`} className="text-sm font-bold tracking-tight hover:text-accent-ink">
              {e.symbol}
            </Link>
          ) : (
            <span className="text-sm font-bold">{e.name}</span>
          )}
          <span className="t-meta">
            {eventLabel(e.event_type)} · {shortDate(e.filed_on)}, {timeOf(e.filed_at)}
          </span>
          {m && !flat && (
            <span className={`inline-flex items-center gap-0.5 text-xs font-semibold tabular-nums ${up ? "text-up" : "text-down"}`}>
              {up ? <ArrowUpRight className="h-3.5 w-3.5" /> : <ArrowDownRight className="h-3.5 w-3.5" />}
              {pct(m.stock_pct)} since
            </span>
          )}
        </div>
        <p className="mt-0.5 text-sm leading-relaxed text-ink">{e.news.line}</p>
      </div>
    </li>
  );
}
