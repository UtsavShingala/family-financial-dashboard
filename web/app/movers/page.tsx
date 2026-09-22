"use client";

import Link from "next/link";
import { useState } from "react";
import { CompanyAvatar } from "@/components/CompanyAvatar";
import { ALL_INDEX, IndexPicker, useIndexes } from "@/components/IndexPicker";
import { CardSkeletons, ErrorNote } from "@/components/States";
import { Card, PageHeader, SectionTitle, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { longDate, pct } from "@/lib/format";
import type { Mover, MoversResponse } from "@/lib/types";

// Movers answers "what is the market doing, and why?". The leaderboard is only useful with the
// news beside it, so every row carries the company's most material filing of the last month.

function Pct({ v }: { v: number }) {
  return <span className={`tabular-nums font-bold ${v > 0 ? "text-up" : v < 0 ? "text-down" : ""}`}>{pct(v, 1)}</span>;
}

function MoverRow({ m, rank }: { m: Mover; rank: number }) {
  return (
    <li className="flex items-start gap-3 px-5 py-3">
      <span className="t-meta w-4 shrink-0 pt-1 text-right tabular-nums">{rank}</span>
      <CompanyAvatar name={m.name} symbol={m.symbol} size="sm" />
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-3">
          <div className="flex min-w-0 flex-wrap items-baseline gap-x-2">
            <Link href={`/stock/${encodeURIComponent(m.symbol)}`} className="t-symbol text-[0.9375rem] hover:text-accent-ink">
              {m.symbol}
            </Link>
            {m.held && (
              <span className="rounded-md bg-accent-wash px-1.5 py-0.5 text-[0.6875rem] font-semibold text-accent-ink">
                You hold it
              </span>
            )}
          </div>
          <Pct v={m.pct} />
        </div>
        <div className="t-meta truncate">
          {m.name}
          {m.industry ? ` · ${m.industry}` : ""} · ₹{m.turnover_cr.toFixed(1)} cr traded a day
        </div>
        {m.news && <p className="mt-0.5 text-[0.8125rem] leading-snug text-ink-2">{m.news.news.line}</p>}
      </div>
    </li>
  );
}

function Board({ title, rows, aside }: { title: string; rows: Mover[]; aside?: React.ReactNode }) {
  return (
    <section className="min-w-0 space-y-3">
      <SectionTitle aside={aside}>{title}</SectionTitle>
      <Card className="overflow-hidden">
        {rows.length ? (
          <ul className="divide-y divide-line">
            {rows.map((m, i) => (
              <MoverRow key={m.symbol} m={m} rank={i + 1} />
            ))}
          </ul>
        ) : (
          <p className="t-meta px-5 py-6">No prices for this window yet.</p>
        )}
      </Card>
    </section>
  );
}

export default function MoversPage() {
  const [window, setWindow] = useState("1d");
  const [index, setIndex] = useState(ALL_INDEX);
  const indexes = useIndexes();
  const { data, error, loading, stale } = useApi<MoversResponse>(`/movers?window=${window}&index=${index}`);
  const sectors = data?.sectors ?? [];
  // Best four and worst four, unless there are not enough to keep those apart: inside the Nifty
  // 50 only a handful of industries have three stocks, and the two ends would then be the same
  // sector twice. Already ordered best first, so the tail is the worst end.
  const strip = sectors.length <= 8 ? sectors : [...sectors.slice(0, 4), ...sectors.slice(-4)];

  return (
    <div className="space-y-7">
      <PageHeader
        title="Movers"
        subtitle="The biggest risers and fallers over a window, with the filing behind each one. Liquid stocks only, so the list is not penny stocks on circuit."
      />

      <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
        <div className={segmentWrap}>
        {(data?.windows ?? []).map((w) => (
          <button
            key={w.key}
            type="button"
            disabled={!w.available}
            onClick={() => setWindow(w.key)}
            title={w.available ? `Last ${w.label}` : "Not enough price history yet"}
            className={`${segmentBtn(w.key === window)} ${w.available ? "" : "cursor-not-allowed opacity-40"}`}
          >
            {w.label}
          </button>
          ))}
        </div>
        <IndexPicker value={index} onChange={setIndex} options={indexes} />
      </div>

      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={2} />}

      {data && (
        <div className={stale ? "space-y-7 opacity-60" : "space-y-7"}>
          {sectors.length > 0 && (
            <section className="space-y-3">
              <SectionTitle>Which sectors moved · middle stock of each</SectionTitle>
              <Card className="grid grid-cols-2 gap-x-8 gap-y-2 p-5 sm:grid-cols-4">
                {strip.map((s) => (
                  <div key={s.industry} className="flex items-baseline justify-between gap-3 border-b border-line pb-1.5">
                    <span className="truncate text-[0.8125rem] font-semibold">{s.industry}</span>
                    <Pct v={s.median_pct} />
                  </div>
                ))}
              </Card>
            </section>
          )}

          <div className="grid gap-x-10 gap-y-7 lg:grid-cols-2">
            <Board title={`Best · ${data.label}`} rows={data.gainers} />
            <Board title={`Worst · ${data.label}`} rows={data.losers} />
          </div>

          <p className="t-meta">
            {longDate(data.from)} to {longDate(data.to)} · {data.sessions} trading{" "}
            {data.sessions === 1 ? "session" : "sessions"} · {data.universe} companies passed the filter (NSE EQ series,
            at least ₹{data.min_turnover_cr} cr traded on the middle day)
            {data.set_aside > 0 && ` · ${data.set_aside} set aside: a split or demerger the price file did not adjust`}.
            Returns are split-safe. The news line is that company&apos;s most material filing in the last{" "}
            {data.news_days} days, which may not be the reason it moved.
          </p>
        </div>
      )}
    </div>
  );
}
