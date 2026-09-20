import Link from "next/link";
import { LiquidityBadge, TierBadge } from "@/components/Badges";
import { MovedText } from "@/components/MovedText";
import { crore, eventLabel, ratio, shortDate, timeOf } from "@/lib/format";
import type { FilingEvent } from "@/lib/types";

function valueText(e: FilingEvent): string | null {
  const o = e.order;
  if (!o || o.amount === null) return null;
  if (o.value_cr !== null) return crore(o.value_cr);
  return `${o.currency ?? ""} ${o.amount.toLocaleString("en-IN")} ${o.unit === "plain" ? "" : (o.unit ?? "")}`.trim();
}

export function EventCard({
  e,
  showCompany = true,
  showDate = false,
}: {
  e: FilingEvent;
  showCompany?: boolean;
  showDate?: boolean;
}) {
  const sized = e.score.order_to_mcap !== null;
  const value = valueText(e);
  const dim = e.score.tier === "NOT_MATERIAL" ? "opacity-50" : "";
  return (
    <article
      className={`rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900 ${dim}`}
    >
      <div className="flex flex-wrap items-start gap-x-4 gap-y-2">
        <div className="min-w-0 flex-1">
          {showCompany && (
            <div className="flex flex-wrap items-center gap-2">
              {e.symbol ? (
                <Link
                  href={`/stock/${encodeURIComponent(e.symbol)}`}
                  className="font-semibold hover:underline"
                >
                  {e.symbol}
                </Link>
              ) : (
                <span className="font-semibold">?</span>
              )}
              <span className="truncate text-sm text-zinc-500">{e.name}</span>
              <LiquidityBadge isSme={e.is_sme} isIlliquid={e.is_illiquid} group={e.group} />
            </div>
          )}
          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-zinc-500">
            <span className="rounded border border-zinc-300 px-1.5 py-0.5 dark:border-zinc-700">
              {eventLabel(e.event_type)}
            </span>
            <span>
              {showDate && `${shortDate(e.filed_on)} · `}
              {timeOf(e.filed_at)} · {e.in_market_hours ? "during market hours" : "after hours"}
            </span>
            {e.mcap_cr !== null && <span>Company size {crore(e.mcap_cr)}</span>}
          </div>
        </div>

        <div className="text-right">
          {sized ? (
            <>
              <div className="text-2xl font-semibold leading-none tabular-nums">
                {ratio(e.score.order_to_mcap)}
              </div>
              <div className="mt-0.5 text-[11px] text-zinc-500">of company value</div>
            </>
          ) : (
            <div className="text-sm text-zinc-400">not sized</div>
          )}
          <div className="mt-1">
            <TierBadge tier={e.score.tier} />
          </div>
        </div>
      </div>

      <p className="mt-3 text-sm leading-relaxed">
        {value && <span className="font-medium">{value}. </span>}
        {e.summary ?? e.headline.slice(0, 260)}
        {e.llm_pending && (
          <span className="ml-1 text-xs text-zinc-400">(plain-language summary pending)</span>
        )}
      </p>

      {e.order?.evidence && (
        <blockquote className="mt-2 border-l-2 border-zinc-300 pl-3 text-xs text-zinc-500 dark:border-zinc-700">
          “{e.order.evidence.slice(0, 240)}”
        </blockquote>
      )}

      <div className="mt-3 flex flex-wrap items-end justify-between gap-3">
        <MovedText e={e} />
        {e.pdf_url && (
          <a
            href={e.pdf_url}
            target="_blank"
            rel="noreferrer"
            className="text-xs text-sky-700 hover:underline dark:text-sky-400"
          >
            Original filing (PDF)
          </a>
        )}
      </div>
    </article>
  );
}
