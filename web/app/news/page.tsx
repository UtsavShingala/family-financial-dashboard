"use client";

import { useState } from "react";
import { Info } from "@/components/Icons";
import { NewsStoryRow, outletName } from "@/components/NewsStoryRow";
import { SignalCard } from "@/components/SignalCard";
import { CardSkeletons, Empty, ErrorNote } from "@/components/States";
import { Card, PageHeader, SectionTitle, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import type { NewsResponse } from "@/lib/types";

// The page reads top to bottom as a briefing: what the news means for the market (signals),
// then the headlines themselves, filterable by sector or topic, then where they come from.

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

const chip = (on: boolean) =>
  `shrink-0 rounded-full border px-3 py-1 text-[0.8125rem] font-semibold transition-colors ${
    on ? "border-accent bg-accent text-on-accent" : "border-line bg-surface text-ink-2 hover:border-line-strong hover:text-ink"
  }`;

export default function NewsPage() {
  const [topic, setTopic] = useState("");
  const [sector, setSector] = useState("");
  const { data, error, loading, stale } = useApi<NewsResponse>(`/news${qs({ topic, sector, hours: 48 })}`);
  const topics = ["", ...(data?.topics ?? [])];

  const outlets = new Map<string, string[]>();
  for (const s of data?.sources ?? []) {
    const name = outletName(s.name);
    outlets.set(name, [...(outlets.get(name) ?? []), FEED_SECTION[s.name] ?? s.name]);
  }

  return (
    <div className="space-y-8">
      <PageHeader
        title="News"
        subtitle="What is happening in India and the world, and what it usually means for which stocks."
      />

      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={2} />}

      {data && (
        <div className={`space-y-8 transition-opacity ${stale ? "opacity-50" : ""}`}>
          <section className="space-y-4">
            <SectionTitle aside={<span className="t-meta">from the last 36 hours of headlines</span>}>
              What the news means for the market
            </SectionTitle>
            {data.signals.length ? (
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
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
            <SectionTitle>Headlines</SectionTitle>
            <div className="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1 pb-1" role="group" aria-label="Sector">
              <button type="button" aria-pressed={!sector} onClick={() => setSector("")} className={chip(!sector)}>
                All sectors
              </button>
              {data.sectors.map((s) => (
                <button key={s.id} type="button" aria-pressed={sector === s.id} onClick={() => setSector(s.id)} className={chip(sector === s.id)}>
                  {s.label} <span className="opacity-70">{s.count}</span>
                </button>
              ))}
            </div>
            <div className={`${segmentWrap} max-w-full overflow-x-auto`} role="group" aria-label="Topic">
              {topics.map((t) => (
                <button key={t || "all"} type="button" aria-pressed={topic === t} onClick={() => setTopic(t)} className={`shrink-0 ${segmentBtn(topic === t)}`}>
                  {t || "All topics"}
                </button>
              ))}
            </div>

            <div className="grid gap-x-8 gap-y-6 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
              <div className="min-w-0">
                {data.latest.length === 0 ? (
                  <Empty title="Nothing here">No headlines for this choice in the last two days.</Empty>
                ) : (
                  <Card className="overflow-hidden">
                    <ul className="divide-y divide-line">
                      {data.latest.map((s) => (
                        <NewsStoryRow key={s.url} s={s} />
                      ))}
                    </ul>
                  </Card>
                )}
              </div>

              <aside className="min-w-0 space-y-6 lg:sticky lg:top-6 lg:self-start">
                <div className="space-y-3">
                  <SectionTitle aside={<span className="t-meta">last 24 hours</span>}>Top stories</SectionTitle>
                  <Card className="overflow-hidden">
                    {data.top.length ? (
                      <ul className="divide-y divide-line">
                        {data.top.map((s) => (
                          <NewsStoryRow key={s.url} s={s} />
                        ))}
                      </ul>
                    ) : (
                      <p className="t-meta px-5 py-6">No stories in the last 24 hours.</p>
                    )}
                  </Card>
                  <p className="t-meta">Ranked by how many outlets carry a story, whether it comes from the RBI or SEBI, and whether it names something that often moves Indian markets.</p>
                </div>

                <div className="space-y-3">
                  <SectionTitle>Where this comes from</SectionTitle>
                  <Card className="p-4">
                    <ul className="space-y-1.5 text-sm">
                      {[...outlets.entries()].map(([name, sections]) => (
                        <li key={name} className="flex gap-2">
                          <span className="w-36 shrink-0 font-semibold">{name}</span>
                          <span className="text-ink-2">{sections.join(", ")}</span>
                        </li>
                      ))}
                    </ul>
                    <p className="t-meta mt-3">
                      Public news feeds, checked every half hour. Only the headline and a line of summary are kept; open a
                      headline to read the story at the outlet.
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
