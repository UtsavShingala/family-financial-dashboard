"use client";

import Link from "next/link";
import { useState } from "react";
import { MineToggle } from "@/components/MineToggle";
import { CardSkeletons, Empty, ErrorNote } from "@/components/States";
import { Card, Chip, PageHeader, SectionTitle, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { dateYear, eventLabel, inDays, pct, price, rupees, shortDate, signedRupees, weekday } from "@/lib/format";
import type { AheadAction, AheadResponse, AheadResult, EventTypesResponse, Reaction } from "@/lib/types";

// What is coming for the family's stocks, each next to what the same event did to the same stock
// before. Sizes come from the record; nothing here says which way a stock will go.

const WINDOWS = [
  { v: 30, label: "30 days" },
  { v: 60, label: "60 days" },
  { v: 90, label: "90 days" },
];

const KIND_LABEL: Record<AheadAction["kind"], string> = {
  dividend: "Dividend",
  bonus: "Bonus",
  split: "Split",
  rights: "Rights issue",
  buyback: "Buyback",
  other: "Corporate action",
};

function Move({ v, digits = 1 }: { v: number; digits?: number }) {
  return <strong className={v >= 0 ? "text-up" : "text-down"}>{pct(v, digits)}</strong>;
}

/** A small scale from −x to +x with the likely range shaded and the recent results as dots. */
function MiniRange({ low, high, recent }: { low: number; high: number; recent: Reaction[] }) {
  const span = Math.ceil(Math.max(2, Math.abs(low), Math.abs(high), ...recent.map((r) => Math.abs(r.excess_pct))) / 2) * 2;
  const x = (v: number) => `${((v + span) / (2 * span)) * 100}%`;
  return (
    <div className="relative h-5 w-full max-w-64" aria-hidden>
      <div className="absolute inset-x-0 top-1/2 h-px bg-line" />
      <div className="absolute top-1/2 h-2 -translate-y-1/2 rounded bg-accent-wash" style={{ left: x(low), width: `calc(${x(high)} - ${x(low)})` }} />
      <div className="absolute top-0 h-5 w-px bg-line-strong" style={{ left: "50%" }} />
      {recent.map((r) => (
        <span
          key={r.day}
          className={`absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-surface ${r.excess_pct >= 0 ? "bg-up" : "bg-down"}`}
          style={{ left: x(r.excess_pct) }}
        />
      ))}
    </div>
  );
}

function ResultsCard({ r }: { r: AheadResult }) {
  const s = r.summary;
  return (
    <li className="space-y-2.5 px-5 py-4 sm:px-6">
      <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
        <Link href={`/stock/${encodeURIComponent(r.symbol)}`} className="text-base font-bold tracking-tight hover:text-accent-ink">
          {r.symbol}
        </Link>
        <span className="t-name min-w-0 truncate">{r.name}</span>
        {r.held && <Chip>You hold</Chip>}
        {r.estimated && <Chip title="Not announced yet: from when it reported the same quarter before">Expected</Chip>}
      </div>

      {s ? (
        <div className="grid gap-x-8 gap-y-2 md:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] md:items-center">
          <p className="text-[0.9375rem] leading-relaxed text-ink-2">
            {s.n === 1 ? "On its one results day on record" : `On its last ${s.n} results days`}: about <strong className="text-ink">±{s.typical_pct.toFixed(1)}%</strong> against the market
            {s.times_normal !== null && ` (${s.times_normal.toFixed(1)}× a normal day)`}, ahead of it {s.up} of {s.n} times.
            {s.range ? (
              <>
                {" "}
                Likely range this time:{" "}
                <strong className="text-ink">
                  {pct(s.range.low_pct)} to {pct(s.range.high_pct)}
                </strong>
                {r.range_rs && (
                  <>
                    {" "}
                    ({signedRupees(r.range_rs[0])} to {signedRupees(r.range_rs[1])} on your {rupees(r.value_rs)})
                  </>
                )}
                .
              </>
            ) : (
              " Too few on record for a range."
            )}
          </p>
          {s.range && <MiniRange low={s.range.low_pct} high={s.range.high_pct} recent={r.recent} />}
        </div>
      ) : (
        <p className="t-meta">No past results days on record for this company yet.</p>
      )}

      {r.recent.length > 0 && (
        <p className="t-meta">
          Recent:{" "}
          {r.recent.map((x, k) => (
            <span key={x.day}>
              {k > 0 && " · "}
              {dateYear(x.day)} <Move v={x.excess_pct} />
            </span>
          ))}
        </p>
      )}
      {r.expected_move && (
        <p className="text-[0.8125rem] text-ink-2">
          Options price about <strong>±{r.expected_move.move_pct.toFixed(1)}%</strong> by {shortDate(r.expected_move.expiry)}
          {r.expected_move.event_move_pct ? `, about ±${r.expected_move.event_move_pct.toFixed(1)}% of it for the results day` : ""}.
        </p>
      )}
      {r.peers.length > 0 && (
        <p className="text-[0.8125rem] text-ink-2">
          Already reported in {r.industry ?? "its industry"}:{" "}
          {r.peers.map((p, k) => (
            <span key={p.symbol}>
              {k > 0 && ", "}
              <Link href={`/stock/${encodeURIComponent(p.symbol)}`} className="font-semibold hover:text-accent-ink">
                {p.symbol}
              </Link>{" "}
              <Move v={p.excess_pct} />
            </span>
          ))}{" "}
          <span className="t-meta">(next session, against the market)</span>
        </p>
      )}
      {r.estimated && (
        <p className="t-meta">
          Not announced yet.{" "}
          {r.estimated.earliest === r.estimated.latest
            ? `Last year it reported the ${shortDate(r.estimated.quarter_end)} quarter on ${shortDate(r.estimated.earliest)}.`
            : `In past years it reported the ${shortDate(r.estimated.quarter_end)} quarter between ${shortDate(r.estimated.earliest)} and ${shortDate(r.estimated.latest)} (${r.estimated.years} years).`}
        </p>
      )}
    </li>
  );
}

function ActionRow({ a }: { a: AheadAction }) {
  const h = a.history;
  return (
    <li className="space-y-1.5 px-5 py-4 sm:px-6">
      <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
        <Link href={`/stock/${encodeURIComponent(a.symbol)}`} className="text-[0.9375rem] font-bold tracking-tight hover:text-accent-ink">
          {a.symbol}
        </Link>
        <span className="t-name min-w-0 truncate">{a.name}</span>
        <Chip>{KIND_LABEL[a.kind]}</Chip>
        {a.held && <Chip>You hold</Chip>}
        {a.amount !== null && <span className="ml-auto text-[0.9375rem] font-bold tabular-nums">{price(a.amount)} a share</span>}
      </div>
      <p className="text-[0.8125rem] text-ink-2">
        {a.kind === "dividend" ? (
          <>
            Buy by <strong className="text-ink">{weekday(a.last_day_to_buy)} {shortDate(a.last_day_to_buy)}</strong> to receive it
            {a.yield_pct !== null && ` · ${a.yield_pct.toFixed(2)}% of today's price`}
            {a.you_receive_rs !== null && (
              <>
                {" "}
                · you receive about <strong className="text-ink">{rupees(a.you_receive_rs)}</strong>
              </>
            )}
          </>
        ) : (
          a.subject
        )}
      </p>
      {h && (
        <p className="t-meta">
          On its last {h.n} ex-dates the price fell by{" "}
          {Math.abs(h.median_kept_pct) < 0.3
            ? "about the dividend"
            : h.median_kept_pct > 0
              ? `less than the dividend (it kept ${pct(h.median_kept_pct)})`
              : `more than the dividend (${pct(h.median_kept_pct)} beyond it)`}
          , against the market; the dividend was about {h.median_yield_pct.toFixed(1)}% of the price.
        </p>
      )}
    </li>
  );
}

function groupByDate<T extends { date: string }>(rows: T[]): [string, T[]][] {
  const out = new Map<string, T[]>();
  for (const r of rows) out.set(r.date, [...(out.get(r.date) ?? []), r]);
  return [...out.entries()];
}

function DayHeader({ date, daysAway, expected }: { date: string; daysAway: number; expected?: boolean }) {
  return (
    <div className="flex items-baseline gap-2.5 border-b border-line bg-surface-2/60 px-5 py-3 sm:px-6">
      <span className="text-[1.0625rem] font-bold tracking-tight">
        {expected ? "Around " : ""}
        {shortDate(date)}
      </span>
      <span className="t-meta">
        {weekday(date)} · {inDays(daysAway)}
      </span>
    </div>
  );
}

function BaseRates() {
  const { data } = useApi<EventTypesResponse>("/event-types");
  if (!data || data.types.length === 0) return null;
  return (
    <section className="space-y-4">
      <SectionTitle>How prices took each kind of news</SectionTitle>
      <p className="t-meta">
        Every filing since {dateYear(data.since)} by companies worth ₹{data.min_mcap_cr} cr or more: the next session&apos;s move against the
        market. &ldquo;Typical&rdquo; is the size either way; the range holds eight in ten.
      </p>
      <Card className="overflow-x-auto">
        <table className="w-full min-w-[36rem] text-[0.875rem] tabular-nums">
          <thead className="t-meta text-left">
            <tr className="border-b border-line">
              <th className="px-5 py-2.5 font-semibold">Kind</th>
              <th className="px-3 py-2.5 text-right font-semibold">Cases</th>
              <th className="px-3 py-2.5 text-right font-semibold">Typical</th>
              <th className="px-3 py-2.5 text-right font-semibold">Went up</th>
              <th className="px-3 py-2.5 text-right font-semibold">Range</th>
              <th className="px-5 py-2.5 text-right font-semibold">5 days after</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {data.types.map((t) => (
              <tr key={t.event_type}>
                <td className="px-5 py-2.5 font-semibold">{eventLabel(t.event_type)}</td>
                <td className="px-3 py-2.5 text-right text-ink-3">{t.n.toLocaleString("en-IN")}</td>
                <td className="px-3 py-2.5 text-right">±{t.typical_pct.toFixed(1)}%</td>
                <td className="px-3 py-2.5 text-right">{Math.round(t.up_share * 100)}%</td>
                <td className="px-3 py-2.5 text-right">
                  {pct(t.low_pct)} to {pct(t.high_pct)}
                </td>
                <td className="px-5 py-2.5 text-right">{t.after_5d_pct === null ? "—" : pct(t.after_5d_pct, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </section>
  );
}

export default function AheadPage() {
  const [days, setDays] = useState(60);
  const [mine, setMine] = useState(true);
  const { data, error, loading, stale } = useApi<AheadResponse>(`/ahead${qs({ days, mine })}`);
  const results = groupByDate(data?.results ?? []);
  const actions = groupByDate(data?.actions ?? []);

  return (
    <div className="space-y-8">
      <PageHeader
        title="Coming up"
        subtitle="Results and ex-dates ahead, each next to what the same event did to the same stock before. The record gives the size of a move, not its direction."
      >
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <div className={segmentWrap} role="group" aria-label="How far ahead">
            {WINDOWS.map((o) => (
              <button key={o.v} type="button" aria-pressed={days === o.v} onClick={() => setDays(o.v)} className={segmentBtn(days === o.v)}>
                {o.label}
              </button>
            ))}
          </div>
          <MineToggle mine={mine} onChange={setMine} />
        </div>
      </PageHeader>

      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={3} />}

      {data && (
        <div className={`space-y-10 transition-opacity ${stale ? "opacity-50" : ""}`}>
          <section className="space-y-4">
            <SectionTitle>Results</SectionTitle>
            {results.length === 0 && (
              <Empty>
                No results {mine ? "for your stocks " : ""}in the next {days} days{mine ? ", announced or expected" : ""}.
              </Empty>
            )}
            {results.map(([date, list]) => (
              <Card key={date} className="overflow-hidden">
                <DayHeader date={date} daysAway={list[0].days_away} expected={list.every((r) => r.estimated)} />
                <ul className="divide-y divide-line">
                  {list.map((r) => (
                    <ResultsCard key={r.symbol} r={r} />
                  ))}
                </ul>
              </Card>
            ))}
          </section>

          <section className="space-y-4">
            <SectionTitle>Dividends, splits, bonuses</SectionTitle>
            {actions.length === 0 && <Empty>None {mine ? "for your stocks " : ""}in the next {days} days.</Empty>}
            {actions.map(([date, list]) => (
              <Card key={date} className="overflow-hidden">
                <DayHeader date={date} daysAway={list[0].days_away} />
                <ul className="divide-y divide-line">
                  {list.map((a) => (
                    <ActionRow key={`${a.symbol}-${a.subject}`} a={a} />
                  ))}
                </ul>
              </Card>
            ))}
          </section>

          <BaseRates />

          <p className="t-meta">
            Results days are measured on {data.method.window}; the range is the {data.method.range} of past moves in the stock&apos;s own normal
            days, scaled to its swing today, and needs {data.method.min_events} results on record. Results times go back to 2020 for your
            holdings and to January 2026 for other companies. Facts about the past, kept inside the family; not a forecast.
          </p>
        </div>
      )}
    </div>
  );
}
