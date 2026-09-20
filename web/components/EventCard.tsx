import Link from "next/link";
import { LiquidityBadge } from "@/components/Badges";
import { FileText } from "@/components/Icons";
import { MovedText } from "@/components/MovedText";
import { RatioMeter } from "@/components/RatioMeter";
import { Card, Chip } from "@/components/ui";
import { crore, eventLabel, sessionLabel, shortDate, tidyQuote, timeOf } from "@/lib/format";
import type { FilingEvent } from "@/lib/types";

function valueText(e: FilingEvent): string | null {
  const o = e.order;
  if (!o || o.amount === null) return null;
  if (o.value_cr !== null) return crore(o.value_cr);
  const unit = o.unit && o.unit !== "plain" ? ` ${o.unit}` : "";
  return `${o.currency ?? ""} ${o.amount.toLocaleString("en-IN")}${unit}`.trim();
}

/**
 * One filing. Reading order: who and what kind of event; how big it is for the company (the
 * meter); what happened in words; whether the price already moved; the source.
 *
 * On a phone these stack in exactly that order. From `md` up the meter moves into a right-hand
 * column beside the header and the text, using named grid areas rather than source order.
 */
export function EventCard({
  e,
  showCompany = true,
  showDate = false,
}: {
  e: FilingEvent;
  showCompany?: boolean;
  showDate?: boolean;
}) {
  const value = valueText(e);
  const sized = e.score.order_to_mcap !== null;
  const muted = e.score.tier === "NOT_MATERIAL";
  const text = e.summary ?? e.headline;

  return (
    <Card as="article" className={`overflow-hidden ${muted ? "opacity-60" : ""}`}>
      <div className="grid gap-x-6 gap-y-3.5 p-4 [grid-template-areas:'head'_'meter'_'body'] sm:p-5 md:grid-cols-[minmax(0,1fr)_210px] md:[grid-template-areas:'head_meter'_'body_meter']">
        <div className="min-w-0 [grid-area:head]">
          {showCompany && (
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
              {e.symbol ? (
                <Link
                  href={`/stock/${encodeURIComponent(e.symbol)}`}
                  className="text-base font-semibold tracking-tight hover:text-accent-ink"
                >
                  {e.symbol}
                </Link>
              ) : (
                <span className="text-base font-semibold">Unknown</span>
              )}
              <span className="min-w-0 truncate text-sm text-ink-2">{e.name}</span>
              <LiquidityBadge isSme={e.is_sme} isIlliquid={e.is_illiquid} group={e.group} />
            </div>
          )}
          <div className={`flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-3 ${showCompany ? "mt-1.5" : ""}`}>
            <Chip>{eventLabel(e.event_type)}</Chip>
            <span>
              {showDate && `${shortDate(e.filed_on)}, `}
              {timeOf(e.filed_at)} · {sessionLabel(e.filed_at, e.in_market_hours)}
            </span>
            {e.mcap_cr !== null && (
              <span>
                · company worth <span className="font-medium text-ink-2">{crore(e.mcap_cr)}</span>
              </span>
            )}
          </div>
        </div>

        <div className="rounded-lg bg-surface-2/70 p-3 [grid-area:meter] md:self-start md:rounded-none md:border-l md:border-line md:bg-transparent md:p-0 md:pl-6">
          <RatioMeter value={e.score.order_to_mcap} tier={e.score.tier} />
        </div>

        <p className="min-w-0 break-words text-[15px] leading-relaxed [grid-area:body]">
          {value && <span className="font-semibold">{value}. </span>}
          <span className={e.summary ? "" : "text-ink-2"}>
            {text.length > 300 ? `${text.slice(0, 300).replace(/\s+\S*$/, "")} …` : text}
          </span>
        </p>
      </div>

      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2.5 border-t border-line bg-surface-2/60 px-4 py-3 sm:px-5">
        <MovedText e={e} />
        {e.pdf_url && (
          <a
            href={e.pdf_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 py-1 text-xs font-medium text-accent-ink hover:underline"
          >
            <FileText className="h-3.5 w-3.5" />
            Read the filing
          </a>
        )}
      </div>

      {sized && e.order?.evidence && (
        <details className="group border-t border-line px-4 py-2.5 text-xs sm:px-5">
          <summary className="cursor-pointer list-none text-ink-3 hover:text-ink-2">
            <span className="group-open:hidden">Show the sentence this number came from</span>
            <span className="hidden group-open:inline">The sentence this number came from</span>
          </summary>
          <blockquote className="mt-2 break-words border-l-2 border-line-strong pl-3 leading-relaxed text-ink-2">
            {tidyQuote(e.order.evidence)}
          </blockquote>
        </details>
      )}
    </Card>
  );
}
