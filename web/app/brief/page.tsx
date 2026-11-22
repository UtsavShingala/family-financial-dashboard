"use client";

import Link from "next/link";
import { EventCard } from "@/components/EventCard";
import { MoodBadge } from "@/components/MoodBadge";
import { NewsStoryRow } from "@/components/NewsStoryRow";
import { CardSkeletons, ErrorNote } from "@/components/States";
import { Card, PageHeader, SectionTitle, StatTile } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { crore, dateYear, pct, rupees, shortDate, weekday } from "@/lib/format";
import type { WeekMover, WeeklyBrief } from "@/lib/types";

// The family's week on one page, from facts already on record. No model writes any of it: each
// line is a number or a filing, and a filing links to the document itself.

const toneOf = (v: number | null) => (v === null ? undefined : v >= 0 ? "up" : "down");

function Movers({ title, items }: { title: string; items: WeekMover[] }) {
  return (
    <Card className="overflow-hidden">
      <div className="t-overline border-b border-line bg-surface-2/60 px-5 py-2.5">{title}</div>
      <ul className="divide-y divide-line">
        {items.map((m) => (
          <li key={m.isin} className="px-5 py-3">
            <div className="flex items-baseline justify-between gap-3">
              <Link href={`/stock/${encodeURIComponent(m.symbol ?? m.isin)}`} className="t-symbol hover:text-accent-ink">
                {m.symbol ?? m.name}
              </Link>
              <span className={`font-bold tabular-nums ${m.pct >= 0 ? "text-up" : "text-down"}`}>{pct(m.pct, 1)}</span>
            </div>
            {m.filings.length > 0 ? (
              m.filings.map((f, i) => (
                <p key={i} className="mt-0.5 text-[0.8125rem] leading-snug text-ink-2">
                  {f.url ? (
                    <a href={f.url} target="_blank" rel="noreferrer" className="hover:underline">
                      {f.line}
                    </a>
                  ) : (
                    f.line
                  )}
                </p>
              ))
            ) : (
              <p className="t-meta mt-0.5">no filing this week: the move came from the market or the stock itself</p>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

export default function BriefPage() {
  const { data, error, loading } = useApi<WeeklyBrief>("/brief");
  const p = data?.portfolio;
  const fii = data?.market.flows_5d.FII ?? null;
  const dii = data?.market.flows_5d.DII ?? null;

  return (
    <div className="space-y-8">
      <PageHeader
        title="This week"
        subtitle={
          data
            ? `${dateYear(data.from)} to ${dateYear(data.to)} · what happened to the family's stocks, and what is coming`
            : "The family's week on one page"
        }
      />
      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={3} />}
      {data && p && (
        <>
          <Card className="grid grid-cols-2 lg:grid-cols-4 lg:divide-x lg:divide-line">
            <div className="p-5 sm:px-6">
              <StatTile label="Your stocks this week" value={pct(p.week_pct, 2)} tone={toneOf(p.week_pct)} hint={`${p.holdings} holdings, today's shares`} />
            </div>
            <div className="p-5 sm:px-6">
              <StatTile label="Nifty fund" value={pct(p.bench_week_pct, 2)} tone={toneOf(p.bench_week_pct)} hint="the same five sessions" />
            </div>
            <div className="p-5 sm:px-6">
              <StatTile label="Worth now" value={rupees(p.value)} hint={`${data.filings_total} filings from your companies`} />
            </div>
            <div className="p-5 sm:px-6">
              <StatTile
                label="Dividends this week"
                value={rupees(data.dividends_total)}
                hint={`${data.dividends.length} ex-date${data.dividends.length === 1 ? "" : "s"}`}
              />
            </div>
          </Card>

          <section className="space-y-4">
            <SectionTitle>Moved most this week</SectionTitle>
            <div className="grid gap-5 md:grid-cols-2">
              <Movers title="Up most" items={data.best} />
              <Movers title="Down most" items={data.worst} />
            </div>
          </section>

          <section className="space-y-4">
            <SectionTitle aside={<Link href="/filings?range=7" className="t-meta hover:text-ink">All filings →</Link>}>
              What your companies filed
            </SectionTitle>
            {data.filings.length ? (
              <div className="space-y-3">
                {data.filings.map((e) => (
                  <EventCard key={e.id} e={e} showDate />
                ))}
              </div>
            ) : (
              <p className="t-meta">No filings from your companies this week.</p>
            )}
          </section>

          <section className="space-y-4">
            <SectionTitle aside={<Link href="/results" className="t-meta hover:text-ink">Calendar →</Link>}>Next week</SectionTitle>
            <Card className="overflow-hidden">
              {data.ahead.meetings.length + data.ahead.corporate_actions.length === 0 ? (
                <p className="t-meta px-5 py-4">Nothing due for your companies in the next seven days.</p>
              ) : (
                <ul className="divide-y divide-line">
                  {data.ahead.meetings.map((m) => (
                    <li key={`m-${m.symbol}-${m.meeting_date}`} className="flex justify-between gap-3 px-5 py-3 text-sm">
                      <span>
                        <strong>{m.symbol}</strong> · {m.is_results ? "results" : "board meeting"}
                      </span>
                      <span className="text-ink-2">
                        {weekday(m.meeting_date)} {shortDate(m.meeting_date)}
                      </span>
                    </li>
                  ))}
                  {data.ahead.corporate_actions.map((c) => (
                    <li key={`c-${c.symbol}-${c.ex_date}-${c.subject}`} className="flex justify-between gap-3 px-5 py-3 text-sm">
                      <span>
                        <strong>{c.symbol}</strong> · {c.subject}
                      </span>
                      <span className="text-ink-2">ex {shortDate(c.ex_date)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </section>

          <section className="space-y-4">
            <SectionTitle>The market&apos;s week</SectionTitle>
            {data.market.mood && <MoodBadge mood={data.market.mood} href="/risk" />}
            {(fii !== null || dii !== null) && (
              <p className="text-[0.9375rem] text-ink-2">
                Over the last five sessions foreign institutions were net{" "}
                <strong className={(fii ?? 0) >= 0 ? "text-up" : "text-down"}>
                  {(fii ?? 0) >= 0 ? "buyers" : "sellers"} of {crore(Math.abs(fii ?? 0))}
                </strong>{" "}
                and Indian institutions net{" "}
                <strong className={(dii ?? 0) >= 0 ? "text-up" : "text-down"}>
                  {(dii ?? 0) >= 0 ? "buyers" : "sellers"} of {crore(Math.abs(dii ?? 0))}
                </strong>
                .
              </p>
            )}
            <Card className="divide-y divide-line overflow-hidden">
              {data.market.stories.map((s, i) => (
                <NewsStoryRow key={s.url} s={s} rank={i + 1} />
              ))}
            </Card>
          </section>
        </>
      )}
    </div>
  );
}
