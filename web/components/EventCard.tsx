import Link from "next/link";
import { LiquidityBadge } from "@/components/Badges";
import { FileText } from "@/components/Icons";
import { MovedText } from "@/components/MovedText";
import { RatioMeter, TIER_STEP } from "@/components/RatioMeter";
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
 * The coloured left edge repeats the size tier, so a list can be scanned without reading.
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
  const edge = TIER_STEP[e.score.tier] ?? "var(--line-strong)";

  return (
    <Card as="article" className={`relative overflow-hidden ${muted ? "opacity-60" : ""}`}>
      <span aria-hidden className="absolute inset-y-0 left-0 w-1" style={{ background: edge }} />

      <div className="grid gap-x-8 gap-y-4 py-5 pl-6 pr-5 [grid-template-areas:'head'_'meter'_'body'] sm:pl-7 sm:pr-6 md:grid-cols-[minmax(0,1fr)_250px] md:[grid-template-areas:'head_meter'_'body_meter'] xl:grid-cols-[minmax(0,1fr)_280px]">
        <div className="min-w-0 [grid-area:head]">
          {showCompany && (
            <div className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
              {e.symbol ? (
                <Link href={`/stock/${encodeURIComponent(e.symbol)}`} className="t-symbol hover:text-accent-ink">
                  {e.symbol}
                </Link>
              ) : (
                <span className="t-symbol">Unknown</span>
              )}
              <span className="t-name min-w-0 truncate">{e.name}</span>
              <span className="self-center">
                <LiquidityBadge isSme={e.is_sme} isIlliquid={e.is_illiquid} group={e.group} />
              </span>
            </div>
          )}
          <div className={`t-meta flex flex-wrap items-center gap-x-2.5 gap-y-1 ${showCompany ? "mt-2" : ""}`}>
            <Chip>{eventLabel(e.event_type)}</Chip>
            <span>
              {showDate && <span className="font-semibold text-ink-2">{shortDate(e.filed_on)}, </span>}
              {timeOf(e.filed_at)} · {sessionLabel(e.filed_at, e.in_market_hours)}
            </span>
            {e.mcap_cr !== null && (
              <span>
                · company worth <span className="font-semibold text-ink-2">{crore(e.mcap_cr)}</span>
              </span>
            )}
          </div>
        </div>

        <div className="rounded-xl bg-surface-2/70 p-4 [grid-area:meter] md:self-start md:rounded-none md:border-l md:border-line md:bg-transparent md:p-0 md:pl-8">
          <RatioMeter value={e.score.order_to_mcap} tier={e.score.tier} />
        </div>

        <p className="t-body min-w-0 max-w-[70ch] break-words [grid-area:body]">
          {value && <strong className="text-[1.0625rem]">{value}. </strong>}
          {text.length > 320 ? `${text.slice(0, 320).replace(/\s+\S*$/, "")} …` : text}
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-3 border-t border-line bg-surface-2/60 py-3.5 pl-6 pr-5 sm:pl-7 sm:pr-6">
        <MovedText e={e} />
        {e.pdf_url && (
          <a
            href={e.pdf_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-sm font-semibold text-accent-ink transition-colors hover:border-accent"
          >
            <FileText />
            Read the filing
          </a>
        )}
      </div>

      {sized && e.order?.evidence && (
        <details className="group border-t border-line py-3 pl-6 pr-5 sm:pl-7 sm:pr-6">
          <summary className="t-meta cursor-pointer list-none hover:text-ink-2">
            <span className="group-open:hidden">▸ Show the sentence this number came from</span>
            <span className="hidden group-open:inline">▾ The sentence this number came from</span>
          </summary>
          <blockquote className="mt-2.5 max-w-[80ch] break-words border-l-2 border-line-strong pl-4 text-sm leading-relaxed text-ink-2">
            {tidyQuote(e.order.evidence)}
          </blockquote>
        </details>
      )}
    </Card>
  );
}
