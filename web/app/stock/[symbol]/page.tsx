"use client";

import { use } from "react";
import { LiquidityBadge } from "@/components/Badges";
import { EventCard } from "@/components/EventCard";
import { ArrowDownRight, ArrowUpRight, Calendar, FileText, Minus, Newspaper, Users } from "@/components/Icons";
import { PriceChart } from "@/components/PriceChart";
import { CardSkeletons, Empty, ErrorNote, Honesty } from "@/components/States";
import { Card, Chip, SectionTitle, StatTile } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { crore, inDays, pct, price, shortDate, timeOf } from "@/lib/format";
import type { StockPage } from "@/lib/types";

function tone(v: number | null | undefined): "up" | "down" | undefined {
  if (v === null || v === undefined || Math.abs(v) < 0.05) return undefined;
  return v > 0 ? "up" : "down";
}

/** Where the last close sits between the lowest and highest price on record. */
function RangeBar({ low, high, close }: { low: number; high: number; close: number }) {
  const pos = high > low ? ((close - low) / (high - low)) * 100 : 50;
  return (
    <div className="mt-2">
      <div className="relative h-1.5 rounded-full bg-track">
        <span
          className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface bg-accent"
          style={{ left: `${Math.min(100, Math.max(0, pos))}%` }}
        />
      </div>
      <div className="mt-1.5 flex justify-between text-[11px] text-ink-3">
        <span>{price(low)}</span>
        <span>{price(high)}</span>
      </div>
    </div>
  );
}

export default function StockPageView({ params }: { params: Promise<{ symbol: string }> }) {
  const { symbol } = use(params);
  const { data, error, loading } = useApi<StockPage>(`/stock/${encodeURIComponent(symbol)}`);

  if (loading) return <CardSkeletons count={3} />;
  if (error) return <ErrorNote message={error} />;
  if (!data) return null;

  const { instrument: i, price: p } = data;
  const d1 = p?.chg_1d_pct ?? null;
  const DeltaIcon = tone(d1) === "up" ? ArrowUpRight : tone(d1) === "down" ? ArrowDownRight : Minus;
  const delivNote =
    p?.deliv_pct != null && p.deliv_pct_avg20 != null
      ? p.deliv_pct > p.deliv_pct_avg20 * 1.25
        ? "more than usual: buyers held on to their shares"
        : p.deliv_pct < p.deliv_pct_avg20 * 0.75
          ? "less than usual: mostly same-day trading"
          : "about its usual level"
      : "share of the day's volume actually taken home";

  return (
    <div className="space-y-8">
      <Card as="header" className="overflow-hidden">
        <div className="flex flex-wrap items-start justify-between gap-6 p-5 sm:p-6">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="break-all text-2xl font-semibold tracking-tight sm:text-3xl">{i.symbol}</h1>
              <LiquidityBadge isSme={i.is_sme} isIlliquid={i.is_illiquid} group={i.group} />
            </div>
            <p className="mt-1 text-lg text-ink-2">{i.name}</p>
            <div className="mt-3 flex flex-wrap items-center gap-1.5">
              {i.cap_bucket && <Chip>{i.cap_bucket}</Chip>}
              {i.mcap_cr !== null && <Chip title="Value of the whole company">{crore(i.mcap_cr)}</Chip>}
              {i.group && <Chip title="BSE trading group">BSE group {i.group}</Chip>}
              {i.industry && <Chip>{i.industry}</Chip>}
              {i.status === "Suspended" && <Chip>Trading suspended</Chip>}
            </div>
          </div>

          {p ? (
            <div className="sm:text-right">
              <div className="text-4xl font-semibold leading-none tracking-tight sm:text-5xl">{price(p.close)}</div>
              <div className="mt-2 flex items-center gap-2 text-sm sm:justify-end">
                <span
                  className={`inline-flex items-center gap-1 font-semibold ${
                    tone(d1) === "up" ? "text-up" : tone(d1) === "down" ? "text-down" : "text-ink-2"
                  }`}
                >
                  <DeltaIcon className="h-4 w-4" />
                  {pct(d1, 2)}
                </span>
                <span className="text-ink-3">on {shortDate(p.date)}</span>
              </div>
            </div>
          ) : (
            <p className="max-w-xs text-sm text-ink-3 sm:text-right">
              No price here. This company is not listed on NSE, which is where our prices come from.
            </p>
          )}
        </div>

        {p && (
          <div className="grid grid-cols-2 gap-x-6 gap-y-5 border-t border-line bg-surface-2/50 p-5 sm:grid-cols-3 sm:p-6 lg:grid-cols-5">
            <StatTile label="1 week" value={pct(p.chg_1w_pct)} tone={tone(p.chg_1w_pct)} hint={p.chg_1w_pct === null ? "needs 6 sessions" : undefined} />
            <StatTile label="1 month" value={pct(p.chg_1m_pct)} tone={tone(p.chg_1m_pct)} hint={p.chg_1m_pct === null ? "needs 22 sessions" : undefined} />
            <div className="col-span-2 sm:col-span-1">
              <div className="text-[11px] font-medium uppercase tracking-wider text-ink-3">
                Range · {p.range_sessions} sessions
              </div>
              {p.range_low !== null && p.range_high !== null && p.close !== null && (
                <RangeBar low={p.range_low} high={p.range_high} close={p.close} />
              )}
            </div>
            <StatTile
              label="Delivery"
              value={p.deliv_pct != null ? `${p.deliv_pct.toFixed(0)}%` : "—"}
              hint={p.deliv_pct_avg20 != null ? `usually ${p.deliv_pct_avg20.toFixed(0)}% · ${delivNote}` : delivNote}
            />
            <StatTile
              label="Close vs day's average"
              value={pct(p.close_vs_vwap_pct, 2)}
              hint={
                p.close_vs_vwap_pct == null
                  ? undefined
                  : p.close_vs_vwap_pct > 0
                    ? "finished above what the average buyer paid"
                    : "finished below what the average buyer paid"
              }
            />
          </div>
        )}
      </Card>

      {p && (
        <section className="space-y-3">
          <SectionTitle aside={<span className="text-xs text-ink-3">{data.bars.length} sessions on record</span>}>
            Closing price
          </SectionTitle>
          <Card className="p-4 sm:p-5">
            <PriceChart bars={data.bars} />
          </Card>
        </section>
      )}

      <section className="space-y-3">
        <SectionTitle icon={<FileText className="h-4 w-4" />}>What happened</SectionTitle>
        {data.filings.length === 0 ? (
          <Empty title="No material filings yet">
            Nothing from this company has passed the noise filter since we started collecting.
          </Empty>
        ) : (
          <ol className="relative space-y-3 border-l border-line pl-5 sm:pl-6">
            {data.filings.map((e) => (
              <li key={e.id} className="relative">
                <span className="absolute -left-[26px] top-6 h-2.5 w-2.5 rounded-full border-2 border-page bg-line-strong sm:-left-[30px]" />
                <EventCard e={e} showCompany={false} showDate />
              </li>
            ))}
          </ol>
        )}
      </section>

      <div className="grid gap-8 lg:grid-cols-2">
        <section className="space-y-3">
          <SectionTitle icon={<Calendar className="h-4 w-4" />}>Coming up</SectionTitle>
          <Card className="divide-y divide-line">
            {data.board_meetings.length === 0 && data.corporate_actions.length === 0 && (
              <p className="p-4 text-sm text-ink-3">Nothing scheduled that we know of.</p>
            )}
            {data.board_meetings.map((m) => (
              <div key={`bm-${m.meeting_date}-${m.purpose}`} className="flex gap-4 p-4 text-sm">
                <div className="w-16 shrink-0">
                  <div className="font-semibold">{shortDate(m.meeting_date)}</div>
                  <div className="text-xs text-ink-3">{inDays(m.days_away)}</div>
                </div>
                <div className="min-w-0">
                  <div className="font-medium">Board meeting</div>
                  <p className="mt-0.5 text-xs leading-relaxed text-ink-2">{m.description ?? m.purpose}</p>
                </div>
              </div>
            ))}
            {data.corporate_actions.map((c) => (
              <div key={`ca-${c.ex_date}-${c.subject}`} className={`flex gap-4 p-4 text-sm ${c.upcoming ? "" : "opacity-60"}`}>
                <div className="w-16 shrink-0">
                  <div className="font-semibold">{shortDate(c.ex_date)}</div>
                  <div className="text-xs text-ink-3">{c.upcoming ? "ex-date" : "passed"}</div>
                </div>
                <div className="min-w-0 font-medium">{c.subject}</div>
              </div>
            ))}
          </Card>
        </section>

        <section className="space-y-3">
          <SectionTitle icon={<Users className="h-4 w-4" />}>Who is trading</SectionTitle>
          <Card className="divide-y divide-line">
            {data.deals.length === 0 && (
              <p className="p-4 text-sm text-ink-3">No bulk or block deals on record.</p>
            )}
            {data.deals.map((d, n) => {
              const buy = d.buy_sell.startsWith("B");
              return (
                <div key={n} className="flex items-start gap-4 p-4 text-sm">
                  <div className="w-16 shrink-0 font-semibold">{shortDate(d.date)}</div>
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-medium" title={d.client_name}>
                      {d.client_name}
                    </div>
                    <div className="mt-0.5 text-xs text-ink-3">
                      <span className={`font-medium ${buy ? "text-up" : "text-down"}`}>
                        {buy ? "▲ Bought" : "▼ Sold"}
                      </span>{" "}
                      {crore(d.value_cr)} at {price(d.price)} · {d.deal_type.toLowerCase()} deal
                    </div>
                  </div>
                </div>
              );
            })}
          </Card>
        </section>
      </div>

      <section className="space-y-3">
        <SectionTitle icon={<Newspaper className="h-4 w-4" />} aside={<span className="text-xs text-ink-3">context only, never a signal</span>}>
          In the news
        </SectionTitle>
        <Card className="divide-y divide-line">
          {data.news.length === 0 && <p className="p-4 text-sm text-ink-3">No matched news items.</p>}
          {data.news.map((n) => (
            <a key={n.url} href={n.url} target="_blank" rel="noreferrer" className="block p-4 text-sm transition-colors hover:bg-surface-2">
              <div className="font-medium leading-snug">{n.title}</div>
              <div className="mt-1 text-xs text-ink-3">
                {n.source} · {shortDate(n.published_at)}
              </div>
            </a>
          ))}
        </Card>
      </section>

      {data.other_filings.length > 0 && (
        <details className="group">
          <summary className="cursor-pointer list-none">
            <SectionTitle aside={<span className="text-xs text-accent-ink group-open:hidden">Show</span>}>
              Routine filings · {data.other_filings.length}
            </SectionTitle>
          </summary>
          <Card className="mt-3 divide-y divide-line">
            {data.other_filings.map((f, n) => (
              <div key={n} className="p-4 text-sm">
                <div className="text-xs text-ink-3">
                  {shortDate(f.filed_at)} {timeOf(f.filed_at)} · {f.subcategory || f.category}
                </div>
                {f.pdf_url ? (
                  <a href={f.pdf_url} target="_blank" rel="noreferrer" className="mt-0.5 block text-ink-2 hover:text-accent-ink">
                    {f.headline || "(no headline)"}
                  </a>
                ) : (
                  <p className="mt-0.5 text-ink-2">{f.headline}</p>
                )}
              </div>
            ))}
          </Card>
        </details>
      )}

      <Honesty />
    </div>
  );
}
