"use client";

import Link from "next/link";
import { useState } from "react";
import { DrawdownChart } from "@/components/DrawdownChart";
import { FanChart } from "@/components/FanChart";
import { Info } from "@/components/Icons";
import { MoodBadge } from "@/components/MoodBadge";
import { sigmaLine } from "@/components/VolatilityNote";
import { CardSkeletons, Empty, ErrorNote } from "@/components/States";
import { GoldCard } from "@/components/GoldCard";
import { SectorConcentration } from "@/components/SectorPanel";
import { Card, Chip, PageHeader, SectionTitle, StatTile, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { pct, rupees, signedRupees } from "@/lib/format";
import type { Drawdown, OutlookResponse, RiskHolding, RiskResponse, StressReplay } from "@/lib/types";

// Words on this page are chosen on purpose: "in N of 100 simulated years", "past", "range",
// "not a forecast". Never chance, expected return, target, signal, buy or sell.

const day = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
const monthYear = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { month: "short", year: "numeric" });

/** "27 May 2026 → 23 Oct 2026 · not back yet" */
function fallSpan(d: Drawdown): string {
  if (d.worst_pct === 0) return "no fall from a high in this period";
  const back = d.recovered ? `back by ${day(d.recovered)} (${d.sessions_to_recover} sessions)` : "not back yet";
  return `${day(d.peak)} → ${day(d.trough)} · ${back}`;
}

const lakh = (v: number) => `₹${(v / 1e5).toFixed(v >= 1e7 ? 0 : 1)} L`;

function Lede({ children }: { children: React.ReactNode }) {
  return <p className="text-[0.9375rem] leading-relaxed text-ink-2">{children}</p>;
}

// --- at a glance ---------------------------------------------------------------------------

function Glance({ r }: { r: RiskResponse }) {
  const p = r.portfolio!;
  const t = r.together!;
  const d = p.drawdown;
  return (
    <Card className="grid grid-cols-2 lg:grid-cols-4 lg:divide-x lg:divide-line">
      <div className="p-5 sm:px-6">
        <StatTile
          label="Moves like"
          value={`${t.bets} stocks`}
          hint={`${p.holdings} holdings that rise and fall together, as if ${t.bets} unrelated ones`}
        />
      </div>
      <div className="p-5 sm:px-6">
        <StatTile
          label="Next to the market"
          value={p.beta !== null ? `${p.beta.toFixed(2)}×` : "—"}
          hint={p.beta !== null ? `when the Nifty fund moved 1%, yours moved about ${p.beta.toFixed(2)}% (weekly)` : "not enough weeks yet"}
        />
      </div>
      <div className="p-5 sm:px-6">
        <StatTile label="Yearly swing" value={p.vol_pct !== null ? `${p.vol_pct.toFixed(1)}%` : "—"} hint={`Nifty fund ${p.bench_vol_pct?.toFixed(1) ?? "—"}%`} />
      </div>
      <div className="p-5 sm:px-6">
        <StatTile label="Worst fall" value={d ? pct(d.worst_pct) : "—"} tone={d && d.worst_pct < 0 ? "down" : undefined} hint={d ? fallSpan(d) : undefined} />
      </div>
    </Card>
  );
}

// --- falls from a high ---------------------------------------------------------------------

function Falls({ r }: { r: RiskResponse }) {
  const p = r.portfolio!;
  const d = p.drawdown;
  const b = p.bench_drawdown;
  return (
    <section className="space-y-4">
      <SectionTitle aside={<span className="t-meta">since {day(r.from!)}</span>}>Falls from a high</SectionTitle>
      <Card className="space-y-4 p-4 sm:p-6">
        {d && b && (
          <Lede>
            Today your holdings are <strong className="text-ink">{d.current_pct === 0 ? "at their high" : `${pct(d.current_pct)} below their high`}</strong>
            {d.current_pct !== 0 && ` of ${day(d.high)}`}. Their deepest fall in this period was{" "}
            <strong className="text-ink">{pct(d.worst_pct)}</strong>; the Nifty fund&apos;s was {pct(b.worst_pct)} ({fallSpan(b)}).
          </Lede>
        )}
        <DrawdownChart points={p.underwater} benchLabel="Nifty fund (NIFTYBEES)" />
        <p className="t-meta">
          This is today&apos;s shares held all along, not what the family actually held on each day: purchases carry no dates
          yet. Prices are in today&apos;s share terms, so a split is not a fall. Dividends are not included.
        </p>
      </Card>
    </section>
  );
}

// --- moving together -----------------------------------------------------------------------

function Together({ r, owner }: { r: RiskResponse; owner: string }) {
  const t = r.together!;
  return (
    <section className="space-y-4">
      <SectionTitle>Do your holdings move together?</SectionTitle>
      <Card className="space-y-5 p-5 sm:p-6">
        <div className="grid gap-5 sm:grid-cols-3">
          <StatTile size="md" label="Money spread like" value={`${t.money_spread} equal holdings`} />
          <StatTile size="md" label="Moves like" value={`${t.bets} unrelated stocks`} />
          <StatTile size="md" label="On the market's worst days" value={`like ${t.bets_bad_days}`} hint={`its ${t.bad_days} worst sessions: a rough figure`} />
        </div>
        <Lede>
          Your money is spread like {t.money_spread} equal-sized holdings, but many of them rise and fall on the same days,
          so day to day the portfolio behaves like about <strong className="text-ink">{t.bets} unrelated stocks</strong>. The
          average pair of holdings moves together with a correlation of {t.avg_corr.toFixed(2)}
          {t.ceiling !== null && (
            <>
              . At that level of togetherness, more shares of the same kind cannot take this number much past{" "}
              <strong className="text-ink">{t.ceiling}</strong>, however many are added; only things that move differently can
            </>
          )}
          .
        </Lede>
        <SectorConcentration owner={owner} />
        {t.groups.length > 0 && (
          <div className="space-y-3 border-t border-line pt-5">
            <h3 className="t-overline">Groups that move together</h3>
            <ul className="grid gap-3 md:grid-cols-2">
              {t.groups.map((g) => (
                <li key={g.symbols.join()} className="rounded-xl border border-line bg-surface-2/50 p-4">
                  <div className="flex flex-wrap gap-1.5">
                    {g.symbols.map((s) => (
                      <Chip key={s}>{s}</Chip>
                    ))}
                  </div>
                  <p className="mt-2.5 text-sm text-ink-2">
                    <strong className="text-ink">{g.money_pct.toFixed(1)}%</strong> of the money ·{" "}
                    <strong className="text-ink">{g.risk_pct.toFixed(1)}%</strong> of the swings · correlation {g.avg_corr.toFixed(2)}
                  </p>
                </li>
              ))}
            </ul>
            <p className="t-meta">
              A group is holdings whose daily moves have an average correlation of at least {t.group_min_corr} with each other.
              Holdings not listed here move mostly on their own.
            </p>
          </div>
        )}
      </Card>
    </section>
  );
}

// --- holding by holding --------------------------------------------------------------------

type SortKey = "swings" | "money" | "fall" | "below" | "beta" | "name";
const SORTS: { key: SortKey; label: string; get: (h: RiskHolding) => number | string | null }[] = [
  { key: "swings", label: "Share of swings", get: (h) => -h.risk_share_pct },
  { key: "money", label: "Money", get: (h) => -h.weight_pct },
  { key: "fall", label: "Worst fall", get: (h) => h.drawdown?.worst_pct ?? null },
  { key: "below", label: "Below high", get: (h) => h.drawdown?.current_pct ?? null },
  { key: "beta", label: "Next to market", get: (h) => (h.beta === null ? null : -h.beta) },
  { key: "name", label: "A to Z", get: (h) => h.symbol },
];

const COLS = "md:grid-cols-[minmax(0,1.3fr)_minmax(0,1.5fr)_minmax(0,0.7fr)_minmax(0,0.7fr)_minmax(0,1.5fr)_minmax(0,1.2fr)]";

function SwingBar({ money, swings }: { money: number; swings: number }) {
  const scale = 20; // % that fills the bar; anything bigger is capped
  const w = (v: number) => `${Math.min(100, (v / scale) * 100)}%`;
  return (
    <div className="space-y-1" aria-hidden>
      <div className="h-1.5 rounded bg-track">
        <div className="h-1.5 rounded bg-ink-3" style={{ width: w(money) }} />
      </div>
      <div className="h-1.5 rounded bg-track">
        <div className="h-1.5 rounded bg-accent" style={{ width: w(swings) }} />
      </div>
    </div>
  );
}

function Holdings({ r }: { r: RiskResponse }) {
  const [sort, setSort] = useState<SortKey>("swings");
  const get = SORTS.find((s) => s.key === sort)!.get;
  const rows = [...r.holdings!].sort((a, b) => {
    const x = get(a);
    const y = get(b);
    if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1;
    return typeof x === "string" ? x.localeCompare(y as string) : x - (y as number);
  });
  return (
    <section className="space-y-4">
      <SectionTitle>Holding by holding</SectionTitle>
      <div className={`${segmentWrap} max-w-full overflow-x-auto`} role="group" aria-label="Sort holdings by">
        {SORTS.map((s) => (
          <button key={s.key} type="button" aria-pressed={sort === s.key} onClick={() => setSort(s.key)} className={`shrink-0 ${segmentBtn(sort === s.key)}`}>
            {s.label}
          </button>
        ))}
      </div>
      <Card className="overflow-hidden">
        <div className={`t-overline hidden gap-x-5 border-b border-line bg-surface-2/60 px-5 py-3 sm:px-6 md:grid ${COLS}`}>
          <span>Company</span>
          <span>Money · share of swings</span>
          <span>Yearly swing</span>
          <span>Next to market</span>
          <span>Worst fall · now</span>
          <span>Moves most with</span>
        </div>
        <ul className="divide-y divide-line">
          {rows.map((h) => (
            <li key={h.isin} className={`grid grid-cols-2 gap-x-5 gap-y-3 px-5 py-4 sm:px-6 md:items-center ${COLS}`}>
              <div className="col-span-2 min-w-0 md:col-span-1">
                <Link href={`/stock/${encodeURIComponent(h.symbol)}`} className="t-symbol text-[0.9375rem] hover:text-accent-ink">
                  {h.symbol}
                </Link>
                <div className="truncate text-[0.8125rem] text-ink-3" title={h.name}>
                  {h.name}
                </div>
                {h.filled && <div className="t-meta mt-0.5">listed {monthYear(h.from)}</div>}
              </div>
              <div className="col-span-2 min-w-0 md:col-span-1">
                <div className="mb-1.5 text-[0.8125rem] tabular-nums text-ink-2">
                  <strong className="text-ink">{h.weight_pct.toFixed(1)}%</strong> of the money ·{" "}
                  <strong className={h.risk_share_pct > h.weight_pct * 1.25 ? "text-down" : "text-ink"}>{h.risk_share_pct.toFixed(1)}%</strong> of the swings
                </div>
                <SwingBar money={h.weight_pct} swings={h.risk_share_pct} />
              </div>
              <div>
                <div className="t-overline md:hidden">Yearly swing</div>
                <div className="font-semibold tabular-nums">{h.vol_pct !== null ? `${h.vol_pct.toFixed(0)}%` : "—"}</div>
                {h.volatility && (
                  <div className={`text-[0.75rem] leading-snug ${Math.abs(h.volatility.today_sigma) >= 2 ? "font-semibold text-warn-ink" : "text-ink-3"}`} title={sigmaLine(h.volatility)}>
                    now ±{h.volatility.now_pct.toFixed(1)}%/day · last {Math.abs(h.volatility.today_sigma).toFixed(1)}σ
                  </div>
                )}
              </div>
              <div>
                <div className="t-overline md:hidden">Next to market</div>
                <div className="font-semibold tabular-nums" title={h.beta_hidden ?? (h.beta_r2 !== null ? `fit R² ${h.beta_r2.toFixed(2)} over ${h.beta_weeks} weeks` : undefined)}>
                  {h.beta !== null ? `${h.beta.toFixed(2)}×` : <span className="text-[0.8125rem] font-normal text-ink-3">{h.beta_hidden}</span>}
                </div>
                {h.beta !== null && h.beta_r2 !== null && h.beta_r2 < 0.3 && <div className="t-meta">loose fit</div>}
              </div>
              <div className="min-w-0">
                <div className="t-overline md:hidden">Worst fall · now</div>
                {h.drawdown ? (
                  <>
                    <div className="tabular-nums">
                      <span className="font-semibold text-down">{pct(h.drawdown.worst_pct)}</span>
                      <span className="text-ink-3"> · now </span>
                      <span className="font-semibold">{h.drawdown.current_pct === 0 ? "at high" : pct(h.drawdown.current_pct)}</span>
                    </div>
                    <div className="t-meta">
                      {h.drawdown.worst_pct === 0
                        ? "no fall yet"
                        : `${monthYear(h.drawdown.peak)} → ${monthYear(h.drawdown.trough)} · ${h.drawdown.recovered ? `back ${monthYear(h.drawdown.recovered)}` : "not back yet"}`}
                    </div>
                  </>
                ) : (
                  "—"
                )}
              </div>
              <div className="min-w-0">
                <div className="t-overline md:hidden">Moves most with</div>
                <div className="text-[0.8125rem] text-ink-2">{h.moves_with.length ? h.moves_with.join(", ") : "mostly on its own"}</div>
              </div>
            </li>
          ))}
        </ul>
      </Card>
      <p className="t-meta">
        <strong>Share of swings</strong> is how much of the portfolio&apos;s day-to-day ups and downs comes from that holding. It
        is bigger than its share of the money when the stock is jumpy and moves with the rest, smaller when it is calm or moves on
        its own; red marks a quarter or more above its money. <strong>Next to market</strong> is how much it moved when the Nifty
        fund moved 1%, on weekly prices, shown only with a year of weeks and a fit that explains something. Worst falls are over
        each company&apos;s own history on record, so a recent listing has a shorter one.
      </p>
    </section>
  );
}

// --- the outlook ---------------------------------------------------------------------------

function Outlook({ o }: { o: OutlookResponse }) {
  const m = o.mine!;
  const f = o.fund!;
  const c = o.checks!;
  const now = m.value_now;
  const months = Math.round((o.window_sessions ?? 0) / 21);
  // single-day runs (block 1) ignore calm and stormy spells and are known to understate a bad
  // year, so only runs of about a month and two months are compared with the main answer
  const p05s = [m.end.p05, c.p05_block_10, c.p05_block_40];
  const spread = Math.max(...p05s) - Math.min(...p05s);
  const vsNow = (v: number) => pct((v / now - 1) * 100);
  return (
    <section className="space-y-4">
      <SectionTitle aside={<span className="t-meta">{o.paths?.toLocaleString("en-IN")} simulated years</span>}>One year ahead: how wide it can be</SectionTitle>
      <Card className="space-y-5 p-4 sm:p-6">
        <Lede>
          Take the last {months} months of real trading days, cut them into runs of about a month, and shuffle them into a new
          year. Do that {o.paths?.toLocaleString("en-IN")} times with today&apos;s holdings. In <strong className="text-ink">90 of 100</strong>{" "}
          of those years, today&apos;s {rupees(now)} ends between <strong className="text-ink">{rupees(m.end.p05)}</strong> and{" "}
          <strong className="text-ink">{rupees(m.end.p95)}</strong>.
        </Lede>
        <div className="grid grid-cols-2 gap-5 lg:grid-cols-4">
          <StatTile size="md" label="Bad year (5 in 100)" value={rupees(m.end.p05)} hint={`${vsNow(m.end.p05)} · Nifty fund ${vsNow(f.end.p05)}`} />
          <StatTile size="md" label="Middle year" value={rupees(m.end.p50)} hint="set to today on purpose" />
          <StatTile size="md" label="Good year (95 in 100 below)" value={rupees(m.end.p95)} hint={`${vsNow(m.end.p95)} · Nifty fund ${vsNow(f.end.p95)}`} />
          <StatTile
            size="md"
            label="Fall on the way"
            value={pct(m.fall_median_pct)}
            hint={`in a middle year; ${pct(m.fall_bad_pct)} in a bad one (Nifty fund ${pct(f.fall_median_pct)} / ${pct(f.fall_bad_pct)})`}
          />
        </div>
        <FanChart fan={o.fan!} valueNow={now} horizon={o.horizon_sessions!} />
        <div className="space-y-2 border-t border-line pt-4">
          {m.worst5_avg !== null && (
            <Lede>
              In the worst 5 of 100 simulated years the holdings end at {rupees(m.worst5_avg)} on average ({signedRupees(m.worst5_avg - now)}). The
              same money in the Nifty fund: {rupees(f.worst5_avg)}.
            </Lede>
          )}
          {spread / now > 0.02 && (
            <p className="flex items-start gap-2 rounded-lg bg-warn-wash px-3.5 py-2.5 text-sm text-warn-ink">
              <Info className="mt-0.5" />
              <span>
                With only {months} months of history, the bad case leans on how the days are grouped: between {lakh(Math.min(...p05s))} and{" "}
                {lakh(Math.max(...p05s))} for runs of half a month to two months. A longer price history will steady it.
              </span>
            </p>
          )}
          <p className="t-meta">
            Not a forecast. The middle is placed at today&apos;s value on purpose, so this shows how wide a year can be, not which way it
            goes. &ldquo;Bad&rdquo; means bad like these {months} months, not the worst possible. Closing prices, buy and hold, no dividends.
          </p>
          <details className="t-meta">
            <summary className="cursor-pointer hover:text-ink-2">How this is worked out</summary>
            <p className="mt-2 leading-relaxed">
              Stationary bootstrap of whole trading days (all holdings and the Nifty fund on the same real day), runs averaging{" "}
              {o.mean_block} sessions, {o.horizon_sessions} sessions ahead, seeded by the last price day so a reload shows the same
              numbers. Each holding&apos;s own average trend is removed, then one common daily factor puts the middle year at today. If the
              past period&apos;s rise were kept in instead, the middle year would be {rupees(c.with_drift_p50)} and the bad one{" "}
              {rupees(c.with_drift_p05)}: that is the past repeating itself, which is why it is not the default.
            </p>
          </details>
        </div>
      </Card>
    </section>
  );
}

function Stress({ o }: { o: OutlookResponse }) {
  const rows = o.stress ?? [];
  const pending = o.stress_pending ?? [];
  if (!rows.length) return null;
  const label = (s: StressReplay) =>
    s.kind === "worst" ? `${s.name.replace(" on record", "")} since ${monthYear(o.window_from!)}` : s.name;
  return (
    <section className="space-y-4">
      <SectionTitle>If a bad stretch came again</SectionTitle>
      <Card className="overflow-hidden">
        <ul className="divide-y divide-line">
          {rows.map((s) => (
            <li key={s.name} className="grid gap-x-6 gap-y-2 px-5 py-4 sm:px-6 md:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,1fr)] md:items-center">
              <div>
                <div className="font-semibold">{label(s)}</div>
                <div className="t-meta">
                  {day(s.from)} → {day(s.to)} · {s.sessions} sessions
                </div>
              </div>
              <div>
                <div className="t-overline">Your holdings, at the worst point</div>
                <div className="mt-1 tabular-nums">
                  <span className="text-[1.0625rem] font-bold text-down">{signedRupees(s.mine.worst_change)}</span>{" "}
                  <span className="text-sm text-ink-2">({pct(s.mine.worst_pct)})</span>
                </div>
              </div>
              <div>
                <div className="t-overline">Same money in the Nifty fund</div>
                <div className="mt-1 tabular-nums">
                  <span className="text-[1.0625rem] font-bold">{signedRupees(s.fund.worst_change)}</span>{" "}
                  <span className="text-sm text-ink-2">({pct(s.fund.worst_pct)})</span>
                </div>
              </div>
            </li>
          ))}
        </ul>
      </Card>
      <p className="t-meta">
        Today&apos;s holdings, in today&apos;s quantities, taken day by day through a real stretch of the past.
        {pending.length > 0 && ` Joins this list once older prices are loaded: ${pending.join(", ")}.`}
      </p>
    </section>
  );
}

function Coverage({ r }: { r: RiskResponse }) {
  const filled = r.filled ?? [];
  const out = r.left_out ?? [];
  const unpriced = r.unpriced ?? [];
  if (!filled.length && !out.length && !unpriced.length) return null;
  return (
    <div className="t-meta space-y-1.5 leading-relaxed">
      {filled.length > 0 && (
        <p>
          {filled.length} holding{filled.length === 1 ? " was" : "s were"} listed after {day(r.from!)}: {filled.join(", ")}. Before they
          listed, their moves are estimated from the market, by how they have moved with it since. Their own worst falls and swings use
          only their real prices.
        </p>
      )}
      {out.length > 0 && (
        <p>
          Too new to include ({out.map((x) => `${x.symbol}, ${x.sessions} sessions`).join("; ")}): left out of the shared numbers, not
          guessed.
        </p>
      )}
      {unpriced.length > 0 && <p>No price on either exchange: {unpriced.map((x) => x.symbol).join(", ")}.</p>}
    </div>
  );
}

// --- page ----------------------------------------------------------------------------------

export default function RiskPage() {
  const [owner, setOwner] = useState("");
  const risk = useApi<RiskResponse>(`/portfolio/risk${qs({ owner })}`);
  const outlook = useApi<OutlookResponse>(`/portfolio/outlook${qs({ owner })}`);
  const r = risk.data;
  const o = outlook.data;

  return (
    <div className="space-y-8">
      <PageHeader
        title="Risk"
        subtitle="How far your holdings have fallen before, how much they move together, and how wide a year can be. Facts about the past, not forecasts."
      />

      {r?.mood && <MoodBadge mood={r.mood} />}

      {r && r.owners.length > 0 && (
        <div className={`${segmentWrap} max-w-full overflow-x-auto`} role="group" aria-label="Whose holdings">
          {["", ...r.owners].map((x) => (
            <button key={x || "all"} type="button" aria-pressed={owner === x} onClick={() => setOwner(x)} className={`shrink-0 ${segmentBtn(owner === x)}`}>
              {x || "Whole family"}
            </button>
          ))}
        </div>
      )}

      {risk.error && <ErrorNote message={risk.error} />}
      {risk.loading && <CardSkeletons count={3} />}

      {r && r.empty && (
        <Empty title="Nothing to measure yet">
          Add at least two priced holdings on the <Link href="/portfolio" className="underline">Portfolio</Link> page.
        </Empty>
      )}

      {r && !r.empty && (
        <div className={`space-y-8 transition-opacity ${risk.stale ? "opacity-50" : ""}`}>
          <Glance r={r} />
          <Falls r={r} />
          <Together r={r} owner={owner} />
          {outlook.error && <ErrorNote message={outlook.error} />}
          {outlook.loading && <CardSkeletons count={1} />}
          {o && !o.empty && (
            <div className={`space-y-8 transition-opacity ${outlook.stale ? "opacity-50" : ""}`}>
              <Outlook o={o} />
              <Stress o={o} />
              <GoldCard owner={owner} />
            </div>
          )}
          <Holdings r={r} />
          <Coverage r={r} />
          <p className="t-meta">
            Based on {r.sessions} sessions of prices, {day(r.from!)} to {day(r.to!)}. Every number here is recomputed from whatever history
            is stored, so it covers more years as older prices are loaded.
          </p>
        </div>
      )}
    </div>
  );
}
