"use client";

import Link from "next/link";
import { useState } from "react";
import { CardSkeletons, ErrorNote } from "@/components/States";
import { Card, SectionTitle, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { pct, rupees, shortDate } from "@/lib/format";
import type { SectorsResponse } from "@/lib/types";

// The portfolio by sector: how much money sits in each, and how your part of it moved next to the
// sector itself. The sector's move is its middle stock, the same number the Movers page shows.

function Pct({ v }: { v: number | null | undefined }) {
  if (v === null || v === undefined) return <span className="text-ink-3">—</span>;
  return <span className={v > 0 ? "text-up" : v < 0 ? "text-down" : "text-ink-2"}>{pct(v, 1)}</span>;
}

const COLS = "md:grid-cols-[minmax(0,1.5fr)_minmax(0,1.5fr)_minmax(0,0.7fr)_minmax(0,0.9fr)_minmax(0,1.6fr)]";

export function SectorPanel({
  owner,
  version,
  selected,
  onSelect,
}: {
  owner: string;
  version: number;
  selected: string | null;
  onSelect: (sector: string | null) => void;
}) {
  const [window, setWindow] = useState("1m");
  const { data, error, stale } = useApi<SectorsResponse>(`/portfolio/sectors${qs({ window, owner, v: version })}`);

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <SectionTitle>By sector</SectionTitle>
        <div className={segmentWrap} role="group" aria-label="Moves over">
          {(data?.windows ?? []).map((w) => (
            <button key={w.key} type="button" disabled={!w.available} aria-pressed={window === w.key} onClick={() => setWindow(w.key)} className={segmentBtn(window === w.key)}>
              {w.label}
            </button>
          ))}
        </div>
      </div>
      {error && <ErrorNote message={error} />}
      {!data && !error && <CardSkeletons count={1} />}
      {data && (
        <Card className={`overflow-hidden transition-opacity ${stale ? "opacity-50" : ""}`}>
          <div className={`t-overline hidden gap-x-5 border-b border-line bg-surface-2/60 px-5 py-2.5 sm:px-6 md:grid ${COLS}`}>
            <span>Sector</span>
            <span>Share of your money</span>
            <span>Yours</span>
            <span>The sector</span>
            <span>Your stocks in it</span>
          </div>
          <ul className="divide-y divide-line">
            {data.sectors.map((s) => {
              const on = selected === s.sector;
              return (
                <li key={s.sector}>
                  <button
                    type="button"
                    aria-pressed={on}
                    onClick={() => onSelect(on ? null : s.sector)}
                    title={on ? "Show every holding" : `Show only ${s.sector} below`}
                    className={`grid w-full grid-cols-2 items-center gap-x-5 gap-y-1.5 px-5 py-2.5 text-left text-[0.875rem] transition-colors hover:bg-surface-2/60 sm:px-6 ${COLS} ${on ? "bg-accent-wash" : ""}`}
                  >
                    <span className="min-w-0 truncate font-semibold">{s.sector}</span>
                    <span className="flex items-center gap-2.5 tabular-nums">
                      <span className="h-2 w-full max-w-28 rounded-full bg-track" aria-hidden>
                        <span className="block h-full rounded-full bg-accent" style={{ width: `${Math.max(1.5, s.weight_pct ?? 0)}%` }} />
                      </span>
                      <span className="shrink-0" title={rupees(s.value)}>
                        {s.weight_pct === null ? "—" : `${s.weight_pct.toFixed(1)}%`}
                      </span>
                    </span>
                    <span className="font-semibold tabular-nums">
                      <span className="t-meta md:hidden">yours </span>
                      <Pct v={s.yours_pct} />
                    </span>
                    <span className="tabular-nums" title={s.sector_count ? `${s.sector_up} of ${s.sector_count} stocks up` : undefined}>
                      <span className="t-meta md:hidden">sector </span>
                      <Pct v={s.sector_pct} />
                    </span>
                    <span className="t-meta col-span-2 truncate md:col-span-1">
                      {s.symbols.slice(0, 3).join(", ")}
                      {s.count > 3 && ` +${s.count - 3}`}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </Card>
      )}
      {data && (
        <p className="t-meta">
          {data.from && data.to && `${shortDate(data.from)} to ${shortDate(data.to)}. `}
          “Yours” is your holdings in the sector as one basket. “The sector” is its middle stock on NSE, as on{" "}
          <Link href="/movers" className="font-semibold text-accent-ink hover:underline">
            Movers
          </Link>
          . Sectors are NSE&apos;s own; companies it does not tag are placed by hand from similar ones
          {data.to_check.length > 0 && ` (least certain: ${data.to_check.map((x) => `${x.symbol} as ${x.sector}`).join(", ")})`}.
        </p>
      )}
    </section>
  );
}

/** One line for pages that are about something else: the biggest sectors and their last move. */
export function SectorStrip() {
  const { data } = useApi<SectorsResponse>("/portfolio/sectors?window=1d");
  const top = (data?.sectors ?? []).filter((s) => (s.weight_pct ?? 0) >= 2).slice(0, 6);
  if (!data || top.length === 0) return null;
  return (
    <section className="space-y-3">
      <SectionTitle
        aside={
          <Link href="/portfolio" className="text-sm font-semibold text-accent-ink hover:underline">
            By sector
          </Link>
        }
      >
        Your sectors · {data.to ? shortDate(data.to) : "last session"}
      </SectionTitle>
      <Card className="grid grid-cols-1 gap-x-8 gap-y-2 p-5 sm:grid-cols-2 lg:grid-cols-3">
        {top.map((s) => (
          <div key={s.sector} className="flex items-baseline justify-between gap-3 border-b border-line pb-1.5 text-[0.8125rem] tabular-nums">
            <span className="min-w-0 truncate font-semibold">
              {s.sector} <span className="t-meta font-normal">{s.weight_pct?.toFixed(0)}%</span>
            </span>
            <span className="shrink-0">
              <Pct v={s.yours_pct} /> <span className="t-meta">sector</span> <Pct v={s.sector_pct} />
            </span>
          </div>
        ))}
      </Card>
    </section>
  );
}

/** For the Risk page: how much rides on the biggest sectors. */
export function SectorConcentration({ owner }: { owner: string }) {
  const { data } = useApi<SectorsResponse>(`/portfolio/sectors${qs({ window: "1d", owner })}`);
  const [a, b, c] = data?.sectors ?? [];
  if (!a || a.weight_pct === null) return null;
  const three = [a, b, c].filter(Boolean).reduce((n, s) => n + (s.weight_pct ?? 0), 0);
  return (
    <p className="text-[0.9375rem] leading-relaxed text-ink-2">
      By sector: <strong className="text-ink">{a.weight_pct.toFixed(0)}% of the money is in {a.sector}</strong> ({a.count}{" "}
      {a.count === 1 ? "company" : "companies"})
      {b && c && `, and the three biggest sectors (with ${b.sector} and ${c.sector}) hold ${three.toFixed(0)}%`}.{" "}
      <Link href="/portfolio" className="font-semibold text-accent-ink hover:underline">
        See all sectors
      </Link>
    </p>
  );
}
