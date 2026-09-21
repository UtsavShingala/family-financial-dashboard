"use client";

import { useState } from "react";
import { Info } from "@/components/Icons";
import { NewsStoryRow } from "@/components/NewsStoryRow";
import { CardSkeletons, Empty, ErrorNote } from "@/components/States";
import { Card, PageHeader, SectionTitle, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import type { NewsResponse } from "@/lib/types";

const TOPIC_HINT: Record<string, string> = {
  "": "Everything from the last two days",
  Policy: "RBI, SEBI, the government, taxes, rules",
  Economy: "Growth, inflation, trade, the rupee",
  World: "Geopolitics and other economies, where it touches markets",
  Commodities: "Crude, gold and metals",
  Markets: "Indices, flows, IPOs",
  "Your companies": "Headlines that name a company the family holds",
};

export default function NewsPage() {
  const [topic, setTopic] = useState("");
  const { data, error, loading, stale } = useApi<NewsResponse>(`/news${qs({ topic, hours: 48 })}`);
  const topics = ["", ...(data?.topics ?? ["Policy", "Economy", "World", "Commodities", "Markets", "Your companies"])];

  return (
    <div className="space-y-8">
      <PageHeader
        title="News"
        subtitle="What is happening in India and the world that can move the market: policy, the economy, geopolitics, commodities. The same story from several outlets is shown once."
      />

      <div className={`${segmentWrap} max-w-full overflow-x-auto`} role="group" aria-label="Topic">
        {topics.map((t) => (
          <button key={t || "all"} type="button" aria-pressed={topic === t} onClick={() => setTopic(t)} className={`shrink-0 ${segmentBtn(topic === t)}`}>
            {t || "All"}
            {data && t && <span className="ml-1.5 text-xs opacity-70 tabular-nums">{data.counts[t] ?? 0}</span>}
          </button>
        ))}
      </div>
      <p className="t-meta -mt-5">{TOPIC_HINT[topic]}</p>

      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={2} />}

      {data && (
        <div className={`grid gap-x-10 gap-y-8 transition-opacity lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)] ${stale ? "opacity-50" : ""}`}>
          <section className="min-w-0 space-y-4">
            <SectionTitle aside={<span className="t-meta">newest first</span>}>Latest</SectionTitle>
            {data.latest.length === 0 ? (
              <Empty title="Nothing here">No headlines on this topic in the last two days.</Empty>
            ) : (
              <Card className="overflow-hidden">
                <ul className="divide-y divide-line">
                  {data.latest.map((s) => (
                    <NewsStoryRow key={s.url} s={s} />
                  ))}
                </ul>
              </Card>
            )}
          </section>

          <aside className="min-w-0 space-y-4 lg:sticky lg:top-6 lg:self-start">
            <SectionTitle aside={<span className="t-meta">last 24 hours</span>}>Top stories</SectionTitle>
            <Card className="overflow-hidden">
              {data.top.length ? (
                <ul className="divide-y divide-line">
                  {data.top.map((s) => (
                    <NewsStoryRow key={s.url} s={s} withSummary={false} />
                  ))}
                </ul>
              ) : (
                <p className="t-meta px-5 py-6">No stories in the last 24 hours.</p>
              )}
            </Card>
            <p className="t-meta flex items-start gap-2">
              <Info className="mt-0.5" />
              <span>
                A story ranks higher when several outlets carry it, when it comes from the RBI or SEBI, or when it names
                something that often moves Indian markets: interest rates, the Fed, crude, tariffs, a war, the budget.
                Headlines only: open one to read it at the source.
              </span>
            </p>
          </aside>
        </div>
      )}
    </div>
  );
}
