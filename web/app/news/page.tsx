"use client";

import { useState } from "react";
import { FlowsStrip } from "@/components/FlowsStrip";
import { Info } from "@/components/Icons";
import { byDay, NewsStoryRow, outletName } from "@/components/NewsStoryRow";
import { SignalCard } from "@/components/SignalCard";
import { CardSkeletons, Empty, ErrorNote } from "@/components/States";
import { Card, PageHeader, SectionTitle, controlClass, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import type { NewsResponse } from "@/lib/types";

// The page reads top to bottom as a briefing: what the news means for the market (signals),
// then the headlines themselves, filterable by topic, sector and how far back, then where they
// come from. One toolbar holds every filter, so the list starts high on the screen.

const FEED_SECTION: Record<string, string> = {
  rbi: "press releases",
  sebi: "press releases and circulars",
  "et-economy": "Economy",
  "et-world": "International",
  "et-markets": "Markets",
  "business-standard-economy": "Economy",
  "business-standard-markets": "Markets",
  "livemint-economy": "Economy",
  "livemint-politics": "Politics",
  "livemint-news": "News",
  "livemint-markets": "Markets",
  "businessline-economy": "Economy",
};

const HOURS = [
  { v: 24, label: "24 hours" },
  { v: 48, label: "2 days" },
  { v: 168, label: "7 days" },
];

export default function NewsPage() {
  const [topic, setTopic] = useState("");
  const [sector, setSector] = useState("");
  const [hours, setHours] = useState(48);
  const { data, error, loading, stale } = useApi<NewsResponse>(`/news${qs({ topic, sector, hours })}`);
  const topics = ["", ...(data?.topics ?? [])];
  const days = byDay(data?.latest ?? []);

  const outlets = new Map<string, string[]>();
  for (const s of data?.sources ?? []) {
    const name = outletName(s.name);
    outlets.set(name, [...(outlets.get(name) ?? []), FEED_SECTION[s.name] ?? s.name]);
  }

  return (
    <div className="space-y-7">
      <PageHeader
        title="News"
        subtitle="What is happening in India and the world, and what it usually means for which stocks."
      />

      <section className="space-y-3">
        <SectionTitle>Who was buying the market</SectionTitle>
        <FlowsStrip />
      </section>

      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={2} />}

      {data && (
        <div className={`space-y-7 transition-opacity ${stale ? "opacity-50" : ""}`}>
          <section className="space-y-3">
            <SectionTitle aside={<span className="t-meta">from the last 36 hours of headlines</span>}>
              What the news means for the market
            </SectionTitle>
            {data.signals.length ? (
              <div className="grid auto-rows-fr gap-3 md:grid-cols-2 xl:grid-cols-3">
                {data.signals.map((s) => (
                  <SignalCard key={s.id} s={s} />
                ))}
              </div>
            ) : (
              <Empty title="No clear signal right now">
                None of the recent headlines says that crude, interest rates, the rupee, foreign money, the monsoon,
                metals or gold moved.
              </Empty>
            )}
            <p className="t-meta flex items-start gap-2">
              <Info className="mt-0.5" />
              <span>
                These are rules of thumb that analysts commonly use, applied to headlines. They say what usually
                happens, not what will happen, and a stock&apos;s own news can outweigh them. &ldquo;Possible&rdquo;
                means the headlines only expect it.
              </span>
            </p>
          </section>

          <section className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-3">
              <div className={`${segmentWrap} max-w-full overflow-x-auto`} role="group" aria-label="Topic">
                {topics.map((t) => (
                  <button
                    key={t || "all"}
                    type="button"
                    aria-pressed={topic === t}
                    onClick={() => setTopic(t)}
                    className={`shrink-0 ${segmentBtn(topic === t)}`}
                  >
                    {t || "All topics"}
                  </button>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <select
                  value={sector}
                  onChange={(e) => setSector(e.target.value)}
                  className={controlClass}
                  aria-label="Sector"
                >
                  <option value="">All sectors</option>
                  {data.sectors.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.label} ({s.count})
                    </option>
                  ))}
                </select>
                <select
                  value={hours}
                  onChange={(e) => setHours(Number(e.target.value))}
                  className={controlClass}
                  aria-label="How far back"
                >
                  {HOURS.map((h) => (
                    <option key={h.v} value={h.v}>
                      Last {h.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid gap-x-8 gap-y-6 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
              <div className="min-w-0 space-y-4">
                {days.length === 0 ? (
                  <Empty title="Nothing here">No headlines for this choice in the period you picked.</Empty>
                ) : (
                  days.map((d) => (
                    <div key={d.key} className="space-y-2">
                      <h3 className="t-overline">
                        {d.label} <span className="font-semibold text-ink-3">· {d.rows.length}</span>
                      </h3>
                      <Card className="overflow-hidden">
                        <ul className="divide-y divide-line">
                          {d.rows.map((s) => (
                            <NewsStoryRow key={s.url} s={s} />
                          ))}
                        </ul>
                      </Card>
                    </div>
                  ))
                )}
              </div>

              <aside className="min-w-0 space-y-6 lg:sticky lg:top-6 lg:self-start">
                <div className="space-y-2">
                  <SectionTitle aside={<span className="t-meta">last 24 hours</span>}>Top stories</SectionTitle>
                  <Card className="overflow-hidden">
                    {data.top.length ? (
                      <ul className="divide-y divide-line">
                        {data.top.map((s, i) => (
                          <NewsStoryRow key={s.url} s={s} rank={i + 1} />
                        ))}
                      </ul>
                    ) : (
                      <p className="t-meta px-5 py-6">No stories in the last 24 hours.</p>
                    )}
                  </Card>
                  <p className="t-meta">
                    Ranked by how many outlets carry a story, whether it comes from the RBI or SEBI, and whether it
                    names something that often moves Indian markets.
                  </p>
                </div>

                <div className="space-y-2">
                  <SectionTitle>Where this comes from</SectionTitle>
                  <Card className="p-4">
                    <ul className="space-y-1 text-[0.8125rem]">
                      {[...outlets.entries()].map(([name, sections]) => (
                        <li key={name} className="flex gap-2">
                          <span className="w-32 shrink-0 font-semibold">{name}</span>
                          <span className="min-w-0 text-ink-2">{sections.join(", ")}</span>
                        </li>
                      ))}
                    </ul>
                    <p className="t-meta mt-3">
                      Public news feeds, checked every half hour. Only the headline and a line of summary are kept; open
                      a headline to read the story at the outlet.
                    </p>
                  </Card>
                </div>
              </aside>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
