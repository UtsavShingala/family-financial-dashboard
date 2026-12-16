"use client";

import Link from "next/link";
import { ActionChip } from "@/components/ActionBlock";
import { CompanyAvatar } from "@/components/CompanyAvatar";
import { ChevronRight } from "@/components/Icons";
import { NewsRow } from "@/components/NewsRow";
import { NewsStoryRow } from "@/components/NewsStoryRow";
import { CardSkeletons, ErrorNote, Honesty } from "@/components/States";
import { MoodBadge } from "@/components/MoodBadge";
import { SectorStrip } from "@/components/SectorPanel";
import { Card, PageHeader, SectionTitle, StatTile } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { inDays, longDate, pct, rupees, shortDate, signedRupees, splitAmount } from "@/lib/format";
import type { HomeResponse, SuggestedAction } from "@/lib/types";

// Home answers "what do I need to know today?", starting from what the family holds: the
// portfolio at a glance, the holdings that need a look, the week's filings from held companies,
// what is coming up for them, and the market's biggest filings for context.

function greeting(): string {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

function tone(v: number | null | undefined): "up" | "down" | undefined {
  if (v === null || v === undefined || Math.abs(v) < 0.005) return undefined;
  return v > 0 ? "up" : "down";
}

function More({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link href={href} className="inline-flex items-center gap-0.5 text-sm font-semibold text-accent-ink hover:underline">
      {children}
      <ChevronRight className="h-4 w-4" />
    </Link>
  );
}

function Quiet({ children }: { children: React.ReactNode }) {
  return <p className="t-meta px-5 py-6">{children}</p>;
}

// Most urgent first. Home shows only the head of this list; the portfolio's Status column has
// every one of them, which is why a long list here would only be the same thing twice.
const RANK: Record<SuggestedAction["code"], number> = { trim: 0, review: 1, watch_results: 2, hard_to_exit: 3, hold: 4 };
const ATTENTION_SHOWN = 6;

/** The rule's first sentence: what is wrong. The advice that follows it is the same on every row. */
function headline(a: SuggestedAction): string {
  const i = a.why.indexOf(". ");
  return i === -1 ? a.why : a.why.slice(0, i + 1);
}

export default function HomePage() {
  const { data, error, loading } = useApi<HomeResponse>("/home");
  const t = data?.portfolio?.totals;
  const attention = [...(data?.portfolio?.attention ?? [])].sort(
    (a, b) => RANK[a.action.code] - RANK[b.action.code] || b.action.reasons.length - a.action.reasons.length
  );
  const flagged = attention.slice(0, ATTENTION_SHOWN);
  // NSE often sends two notices for one meeting (RAMASTEEL did on 22 Sept): one row per company
  // per day, marked as a results day if either notice says so
  const meetings = new Map<string, { symbol: string; date: string; days: number; results: boolean }>();
  for (const m of data?.coming_up.meetings ?? []) {
    const k = `${m.symbol}-${m.meeting_date}`;
    const seen = meetings.get(k);
    meetings.set(k, {
      symbol: m.symbol,
      date: m.meeting_date,
      days: m.days_away,
      results: (seen?.results ?? false) || m.is_results,
    });
  }
  const coming = [
    ...[...meetings.entries()].map(([k, m]) => ({
      key: `m-${k}`,
      date: m.date,
      days: m.days,
      symbol: m.symbol,
      what: m.results ? "Results day: the board meets to approve results" : "Board meeting",
    })),
    ...(data?.coming_up.corporate_actions ?? []).map((c) => {
      const { label, amount } = splitAmount(c.subject);
      return {
        key: `c-${c.symbol}-${c.ex_date}-${c.subject}`,
        date: c.ex_date,
        days: c.days_away,
        symbol: c.symbol,
        what: `${label}${amount ? ` of ${amount}` : ""}: ex-date, buy before it to receive it`,
      };
    }),
  ].sort((a, b) => a.date.localeCompare(b.date));

  return (
    <div className="space-y-8">
      <PageHeader
        title={greeting()}
        subtitle={`${data ? `${longDate(data.today)} · ` : ""}what matters today for the family's stocks, and the biggest news in the market`}
      />

      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={2} />}

      {data && (
        <>
          {data.mood && <MoodBadge mood={data.mood} href="/risk" />}
          {t ? (
            <Card className="grid grid-cols-2 lg:grid-cols-4 lg:divide-x lg:divide-line">
              <div className="p-5 sm:px-6">
                <StatTile label="Portfolio worth" value={rupees(t.value)} hint={`${t.positions} companies`} />
              </div>
              <div className="p-5 sm:px-6">
                <StatTile
                  label="Last session"
                  value={signedRupees(t.day_change)}
                  tone={tone(t.day_change)}
                  hint={`${pct(t.day_change_pct, 2)} in one day`}
                />
              </div>
              <div className="p-5 sm:px-6">
                <StatTile label="Profit / loss" value={signedRupees(t.pnl)} tone={tone(t.pnl)} hint={`${pct(t.pnl_pct, 2)} on what you paid`} />
              </div>
              <div className="p-5 sm:px-6">
                <StatTile
                  label="Needs a look"
                  value={attention.length}
                  hint={
                    attention.length
                      ? `of ${t.positions} · ${flagged
                          .slice(0, 3)
                          .map((a) => a.symbol ?? a.name)
                          .join(", ")}${attention.length > 3 ? ` +${attention.length - 3}` : ""}`
                      : "nothing flagged"
                  }
                />
              </div>
            </Card>
          ) : (
            <Card className="flex flex-wrap items-center justify-between gap-4 p-5 sm:p-6">
              <p className="text-[0.9375rem] text-ink-2">
                Add the family&apos;s stocks to see their news, results dates and dividends here first.
              </p>
              <More href="/portfolio">Add holdings</More>
            </Card>
          )}

          {t && <SectorStrip />}

          <div className="grid gap-x-10 gap-y-8 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
            <section className="min-w-0 space-y-4">
              <SectionTitle aside={<More href="/portfolio">Portfolio</More>}>News on your stocks · last 7 days</SectionTitle>
              <Card className="overflow-hidden">
                {data.my_news.length ? (
                  <ul className="divide-y divide-line">
                    {data.my_news.map((e) => (
                      <NewsRow key={e.id} e={e} />
                    ))}
                  </ul>
                ) : (
                  <Quiet>
                    {data.holds_anything
                      ? "None of your companies filed anything that matters in the last 7 days."
                      : "No holdings yet."}
                  </Quiet>
                )}
              </Card>
            </section>

            <div className="min-w-0 space-y-8">
              <section className="space-y-4">
                <SectionTitle aside={attention.length > ATTENTION_SHOWN ? <More href="/portfolio">All {attention.length}</More> : undefined}>
                  Needs a look
                </SectionTitle>
                <Card className="overflow-hidden">
                  {attention.length ? (
                    <ul className="divide-y divide-line">
                      {flagged.map((a) => (
                        <li key={a.isin} className="flex items-start gap-3 px-5 py-3">
                          <CompanyAvatar name={a.name} symbol={a.symbol} size="sm" />
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <Link href={`/stock/${encodeURIComponent(a.symbol ?? a.isin)}`} className="t-symbol text-[0.9375rem] hover:text-accent-ink">
                                {a.symbol ?? a.name}
                              </Link>
                              <ActionChip action={a.action} />
                            </div>
                            <p className="mt-0.5 text-[0.8125rem] leading-snug text-ink-2" title={a.action.why}>
                              {headline(a.action)}
                            </p>
                          </div>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <Quiet>{data.holds_anything ? "Nothing is flagged right now." : "No holdings yet."}</Quiet>
                  )}
                </Card>
              </section>

              <section className="space-y-4">
                <SectionTitle aside={<More href="/results">Calendar</More>}>Coming up · next 14 days</SectionTitle>
                <Card className="overflow-hidden">
                  {coming.length ? (
                    <ul className="divide-y divide-line">
                      {coming.map((c) => (
                        <li key={c.key} className="flex gap-4 px-5 py-3">
                          <div className="w-16 shrink-0">
                            <div className="text-sm font-bold">{shortDate(c.date)}</div>
                            <div className="t-meta">{inDays(c.days)}</div>
                          </div>
                          <div className="min-w-0">
                            <Link href={`/stock/${encodeURIComponent(c.symbol)}`} className="text-sm font-bold hover:text-accent-ink">
                              {c.symbol}
                            </Link>
                            <p className="text-sm leading-relaxed text-ink-2">{c.what}</p>
                          </div>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <Quiet>
                      {data.holds_anything
                        ? "No results dates or dividends for your companies in the next 14 days."
                        : "No holdings yet."}
                    </Quiet>
                  )}
                </Card>
              </section>
            </div>
          </div>

          <section className="space-y-4">
            <SectionTitle aside={<More href="/news">All news</More>}>Top stories in India and the world</SectionTitle>
            <Card className="overflow-hidden">
              {data.news_top.length ? (
                <ul className="divide-y divide-line">
                  {data.news_top.map((s) => (
                    <NewsStoryRow key={s.url} s={s} withSummary={false} />
                  ))}
                </ul>
              ) : (
                <Quiet>No stories in the last 24 hours.</Quiet>
              )}
            </Card>
          </section>

          <section className="space-y-4">
            <SectionTitle aside={<More href="/filings?range=7">All filings</More>}>Biggest company filings</SectionTitle>
            <Card className="overflow-hidden">
              {data.market_top.length ? (
                <ul className="divide-y divide-line">
                  {data.market_top.map((e) => (
                    <NewsRow key={e.id} e={e} />
                  ))}
                </ul>
              ) : (
                <Quiet>No material filings in the last few days.</Quiet>
              )}
            </Card>
          </section>

          <Honesty />
        </>
      )}
    </div>
  );
}
