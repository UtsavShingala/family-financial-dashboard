"use client";

import { use } from "react";
import { LiquidityBadge } from "@/components/Badges";
import { EventCard } from "@/components/EventCard";
import { Sparkline } from "@/components/Sparkline";
import { Empty, ErrorNote, Honesty, Loading } from "@/components/States";
import { useApi } from "@/components/useApi";
import { crore, pct, price, shortDate, timeOf } from "@/lib/format";
import type { StockPage } from "@/lib/types";

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div>
      <div className="text-[11px] uppercase tracking-wide text-zinc-500">{label}</div>
      <div className="text-base font-medium tabular-nums">{value}</div>
      {hint && <div className="text-[11px] text-zinc-500">{hint}</div>}
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">{title}</h2>
      {children}
    </section>
  );
}

const box = "rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900";

export default function StockPageView({ params }: { params: Promise<{ symbol: string }> }) {
  const { symbol } = use(params);
  const { data, error, loading } = useApi<StockPage>(`/stock/${encodeURIComponent(symbol)}`);

  if (loading) return <Loading what={`Loading ${decodeURIComponent(symbol)}`} />;
  if (error) return <ErrorNote message={error} />;
  if (!data) return null;

  const { instrument: i, price: p } = data;
  const delivNote =
    p?.deliv_pct != null && p.deliv_pct_avg20 != null
      ? p.deliv_pct > p.deliv_pct_avg20 * 1.25
        ? "more shares than usual were taken for delivery"
        : p.deliv_pct < p.deliv_pct_avg20 * 0.75
          ? "mostly intraday trading, fewer deliveries than usual"
          : "in line with its usual level"
      : undefined;

  return (
    <div className="space-y-8">
      <header className={`${box} space-y-4`}>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold">{i.symbol}</h1>
              <LiquidityBadge isSme={i.is_sme} isIlliquid={i.is_illiquid} group={i.group} />
            </div>
            <div className="text-zinc-600 dark:text-zinc-300">{i.name}</div>
            <p className="mt-1 text-sm text-zinc-500">
              {i.plain_line}
              {i.industry && ` · ${i.industry}`}
            </p>
          </div>
          {p && (
            <div className="text-right">
              <div className="text-2xl font-semibold tabular-nums">{price(p.close)}</div>
              <div className="text-xs text-zinc-500">close on {shortDate(p.date)}</div>
            </div>
          )}
        </div>

        {p ? (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            <Stat label="1 day" value={pct(p.chg_1d_pct)} />
            <Stat label="1 week" value={pct(p.chg_1w_pct)} />
            <Stat label="1 month" value={pct(p.chg_1m_pct)} />
            <Stat
              label="Range"
              value={`${price(p.range_low)} – ${price(p.range_high)}`}
              hint={`over ${p.range_sessions} sessions on record`}
            />
            <Stat
              label="Delivery"
              value={p.deliv_pct != null ? `${p.deliv_pct.toFixed(0)}%` : "—"}
              hint={
                p.deliv_pct_avg20 != null
                  ? `usual ${p.deliv_pct_avg20.toFixed(0)}%: ${delivNote}`
                  : "share of volume taken for delivery"
              }
            />
            <Stat
              label="Close vs average price"
              value={pct(p.close_vs_vwap_pct)}
              hint="closed above or below the day's average traded price"
            />
          </div>
        ) : (
          <p className="text-sm text-zinc-500">
            No price data here. This company is not listed on NSE, which is where our prices come from.
          </p>
        )}
        {data.bars.length > 1 && <Sparkline bars={data.bars} />}
      </header>

      <Section title="What happened">
        {data.filings.length === 0 ? (
          <Empty>No material filings on record yet for this company.</Empty>
        ) : (
          <div className="space-y-3">
            {data.filings.map((e) => (
              <EventCard key={e.id} e={e} showCompany={false} showDate />
            ))}
          </div>
        )}
      </Section>

      <div className="grid gap-8 lg:grid-cols-2">
        <Section title="Coming up">
          <div className={box}>
            {data.board_meetings.length === 0 && data.corporate_actions.length === 0 ? (
              <p className="text-sm text-zinc-500">Nothing scheduled that we know of.</p>
            ) : (
              <ul className="space-y-3 text-sm">
                {data.board_meetings.map((m) => (
                  <li key={`bm-${m.meeting_date}-${m.purpose}`}>
                    <span className="font-medium">{shortDate(m.meeting_date)}</span>{" "}
                    <span className="text-zinc-500">
                      ({m.days_away === 0 ? "today" : `in ${m.days_away} day${m.days_away === 1 ? "" : "s"}`})
                    </span>
                    : board meeting. {m.description ?? m.purpose}
                  </li>
                ))}
                {data.corporate_actions.map((c) => (
                  <li key={`ca-${c.ex_date}-${c.subject}`} className={c.upcoming ? "" : "text-zinc-500"}>
                    <span className="font-medium">{shortDate(c.ex_date)}</span>: {c.subject}
                    {!c.upcoming && " (past)"}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Section>

        <Section title="Who is trading">
          <div className={box}>
            {data.deals.length === 0 ? (
              <p className="text-sm text-zinc-500">No bulk or block deals on record.</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {data.deals.map((d, n) => (
                  <li key={n}>
                    <span className="font-medium">{shortDate(d.date)}</span>:{" "}
                    <span className={d.buy_sell.startsWith("B") ? "text-emerald-700 dark:text-emerald-400" : "text-red-700 dark:text-red-400"}>
                      {d.buy_sell.startsWith("B") ? "bought" : "sold"}
                    </span>{" "}
                    {crore(d.value_cr)} at {price(d.price)} by {d.client_name}
                    <span className="text-zinc-500"> ({d.deal_type.toLowerCase()} deal)</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Section>
      </div>

      <Section title="In the news">
        <div className={box}>
          {data.news.length === 0 ? (
            <p className="text-sm text-zinc-500">No matched news items. News is context only, never a signal here.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {data.news.map((n) => (
                <li key={n.url}>
                  <a href={n.url} target="_blank" rel="noreferrer" className="hover:underline">
                    {n.title}
                  </a>
                  <span className="text-xs text-zinc-500">
                    {" "}
                    · {n.source} · {shortDate(n.published_at)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </Section>

      {data.other_filings.length > 0 && (
        <Section title="Other filings (routine)">
          <div className={box}>
            <ul className="space-y-2 text-sm">
              {data.other_filings.map((f, n) => (
                <li key={n} className="text-zinc-600 dark:text-zinc-300">
                  <span className="text-xs text-zinc-500">
                    {shortDate(f.filed_at)} {timeOf(f.filed_at)} · {f.subcategory || f.category}
                  </span>
                  <br />
                  {f.pdf_url ? (
                    <a href={f.pdf_url} target="_blank" rel="noreferrer" className="hover:underline">
                      {f.headline || "(no headline)"}
                    </a>
                  ) : (
                    f.headline
                  )}
                </li>
              ))}
            </ul>
          </div>
        </Section>
      )}
      <Honesty />
    </div>
  );
}
