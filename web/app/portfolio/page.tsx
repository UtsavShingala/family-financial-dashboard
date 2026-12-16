"use client";

import Link from "next/link";
import { useState } from "react";
import { LiquidityBadge } from "@/components/Badges";
import { BuyDatesPanel } from "@/components/BuyDatesPanel";
import { CompanyAvatar } from "@/components/CompanyAvatar";
import { HoldingForm } from "@/components/HoldingForm";
import { ImportPanel } from "@/components/ImportPanel";
import { ActionBlock, ActionChip } from "@/components/ActionBlock";
import { FiguresPanel } from "@/components/FiguresPanel";
import { HealthList } from "@/components/HealthList";
import { ArrowDownRight, ArrowUpRight, Minus } from "@/components/Icons";
import { PerformancePanel } from "@/components/PerformancePanel";
import { ReturnsStrip } from "@/components/ReturnsStrip";
import { SalesBlock } from "@/components/SalesBlock";
import { SectorPanel } from "@/components/SectorPanel";
import { SplitNote } from "@/components/SplitNote";
import { CardSkeletons, Empty, ErrorNote, Honesty } from "@/components/States";
import { Card, Chip, PageHeader, SectionTitle, StatTile, controlClass, segmentBtn, segmentWrap } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { api, qs } from "@/lib/api";
import { pct, price, rupees, shortDate, signedRupees } from "@/lib/format";
import type { Lot, PortfolioResponse, Position, SuggestedAction } from "@/lib/types";

function tone(v: number | null | undefined): "up" | "down" | undefined {
  if (v === null || v === undefined || Math.abs(v) < 0.005) return undefined;
  return v > 0 ? "up" : "down";
}

const toneText = (v: number | null | undefined) =>
  tone(v) === "up" ? "text-up" : tone(v) === "down" ? "text-down" : "text-ink-2";

/** A gain or loss: never colour alone, the sign and the arrow say the same thing. */
function Gain({ amount, percent, big = false }: { amount: number | null; percent: number | null; big?: boolean }) {
  if (amount === null) return <span className="t-meta">no price data</span>;
  const Icon = tone(amount) === "up" ? ArrowUpRight : tone(amount) === "down" ? ArrowDownRight : Minus;
  return (
    <div className={toneText(amount)}>
      <div className={`inline-flex items-center gap-1 font-bold tracking-tight tabular-nums ${big ? "text-lg" : "text-[0.9375rem]"}`}>
        <Icon className={big ? "h-5 w-5" : "h-4 w-4"} />
        {signedRupees(amount)}
      </div>
      <div className="text-[0.8125rem] font-medium tabular-nums">{pct(percent, 2)}</div>
    </div>
  );
}

type SortKey = "company" | "sector" | "shares" | "avg" | "price" | "today" | "value" | "pnl" | "pnlPct" | "status";

// most urgent first when the Status column is sorted
const ACTION_RANK: Record<SuggestedAction["code"], number> = {
  trim: 0,
  review: 1,
  watch_results: 2,
  hard_to_exit: 3,
  hold: 4,
};

/** One short line under the status chip; the full reasoning is in Details. */
function shortWhy(a: SuggestedAction): string {
  if (a.code === "review") return a.why.split(":")[1]?.split(".")[0]?.trim() ?? "";
  if (a.code === "hold") return a.why.startsWith("One warning") ? (a.reasons[0] ?? "") : "";
  return a.reasons[0] ?? "";
}

interface SortDef {
  key: SortKey;
  label: string;
  hint: string;
  firstDesc: boolean;
  get: (p: Position) => number | string | null;
}

// One entry per number a row shows, grouped by the column it sits in. A first click gives text
// A to Z and numbers largest first. A holding with no price goes last whichever way it runs.
const SORT_COLUMNS: SortDef[][] = [
  [
    { key: "company", label: "Company", hint: "name", firstDesc: false, get: (p) => (p.symbol ?? p.name).toUpperCase() },
    { key: "sector", label: "Sector", hint: "sector", firstDesc: false, get: (p) => p.industry },
  ],
  [
    { key: "shares", label: "Shares", hint: "number of shares", firstDesc: true, get: (p) => p.qty },
    { key: "avg", label: "Avg price", hint: "average buy price", firstDesc: true, get: (p) => p.avg_price },
  ],
  [
    { key: "price", label: "Price", hint: "price now", firstDesc: true, get: (p) => p.close },
    { key: "today", label: "Today", hint: "today's change", firstDesc: true, get: (p) => p.day_change_pct },
  ],
  [{ key: "value", label: "Value · share", hint: "value", firstDesc: true, get: (p) => p.value }],
  [
    { key: "pnl", label: "Profit ₹", hint: "profit or loss in rupees", firstDesc: true, get: (p) => p.pnl },
    { key: "pnlPct", label: "%", hint: "profit or loss in percent", firstDesc: true, get: (p) => p.pnl_pct },
  ],
  [{ key: "status", label: "Status", hint: "what needs a look first", firstDesc: false, get: (p) => ACTION_RANK[p.action.code] }],
];
const SORTS = SORT_COLUMNS.flat();

// the API's own name for holdings with no sector, so picking that row filters to them
const SECTOR_UNKNOWN = "Sector not known";

function sortPositions(rows: Position[], key: SortKey, desc: boolean): Position[] {
  const get = SORTS.find((c) => c.key === key)!.get;
  return [...rows].sort((a, b) => {
    const x = get(a);
    const y = get(b);
    if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1;
    const order = typeof x === "string" ? x.localeCompare(y as string) : x - (y as number);
    return desc ? -order : order;
  });
}

// company · holding · price · value · profit · status · details
const COLS = "md:grid-cols-[minmax(0,1.6fr)_minmax(0,0.9fr)_minmax(0,0.9fr)_minmax(0,1fr)_minmax(0,0.9fr)_minmax(0,1.4fr)_auto]";

function PositionRow({
  p,
  owners,
  onChanged,
}: {
  p: Position;
  owners: string[];
  onChanged: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Lot | null>(null);
  const [confirming, setConfirming] = useState<number | null>(null);

  const [removeError, setRemoveError] = useState<string | null>(null);
  async function remove(id: number) {
    setRemoveError(null);
    try {
      await api(`/portfolio/holdings/${id}`, { method: "DELETE" });
      onChanged();
    } catch (e) {
      // e.g. a recorded sale needs this purchase: say so instead of silently doing nothing
      setRemoveError(e instanceof Error ? e.message : "could not delete");
    } finally {
      setConfirming(null);
    }
  }

  return (
    <li>
      <div className={`grid grid-cols-2 items-center gap-x-5 gap-y-3 px-5 py-3 sm:px-6 ${COLS}`}>
        <div className="col-span-2 flex min-w-0 items-start gap-3 md:col-span-1">
          <CompanyAvatar name={p.name} symbol={p.symbol} />
          <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
            <Link href={`/stock/${encodeURIComponent(p.symbol ?? p.isin)}`} className="t-symbol text-[0.9375rem] hover:text-accent-ink">
              {p.symbol ?? p.isin}
            </Link>
            <span className="self-center">
              <LiquidityBadge isSme={p.is_sme} isIlliquid={p.is_illiquid} group={p.group} />
            </span>
          </div>
          <div className="t-name truncate text-[0.8125rem]">{p.name}</div>
          <div className="t-meta truncate text-xs">{p.industry ?? SECTOR_UNKNOWN}</div>
          </div>
        </div>

        <div className="min-w-0">
          <div className="t-overline md:hidden">Holding</div>
          <div className="text-sm font-semibold tabular-nums">{p.qty.toLocaleString("en-IN")} shares</div>
          <div className="t-meta text-xs tabular-nums">avg {price(p.avg_price)}</div>
        </div>

        <div className="min-w-0">
          <div className="t-overline md:hidden">Price now</div>
          <div className="text-[0.9375rem] font-semibold tabular-nums">{price(p.close)}</div>
          <div className={`text-[0.8125rem] font-medium tabular-nums ${toneText(p.day_change_pct)}`}>
            {p.close === null ? <span className="t-meta font-normal">no price yet</span> : `${pct(p.day_change_pct, 2)} today`}
          </div>
        </div>

        <div className="min-w-0">
          <div className="t-overline md:hidden">Value</div>
          <div className="text-base font-bold tabular-nums">{rupees(p.value ?? p.invested)}</div>
          {p.weight_pct !== null ? (
            <div className="mt-1.5 flex items-center gap-2" title={`${p.weight_pct.toFixed(1)}% of the portfolio`}>
              <div className="h-1.5 w-full max-w-24 rounded-full bg-track">
                <div className="h-full rounded-full bg-accent" style={{ width: `${Math.max(2, p.weight_pct)}%` }} />
              </div>
              <span className="t-meta tabular-nums">{p.weight_pct.toFixed(p.weight_pct < 10 ? 1 : 0)}%</span>
            </div>
          ) : (
            <div className="t-meta">what you paid</div>
          )}
        </div>

        <div className="min-w-0">
          <div className="t-overline md:hidden">Profit / loss</div>
          <Gain amount={p.pnl} percent={p.pnl_pct} />
        </div>

        <div className="col-span-2 min-w-0 md:col-span-1">
          <div className="t-overline md:hidden">Status</div>
          <button type="button" onClick={() => setOpen(true)} className="block max-w-full text-left" title={p.action.why}>
            <ActionChip action={p.action} />
            {shortWhy(p.action) && <span className="t-meta mt-1 line-clamp-2 block">{shortWhy(p.action)}</span>}
          </button>
        </div>

        <div className="col-span-2 md:col-span-1 md:text-right">
          <button
            type="button"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
            className="rounded-lg border border-line bg-surface px-3 py-1.5 text-[0.8125rem] font-semibold text-accent-ink transition-colors hover:border-accent"
          >
            {open ? "Hide" : "Details"}
          </button>
        </div>
      </div>

      {open && (
        <div className="space-y-3 border-t border-line bg-surface-2/60 px-5 py-5 sm:px-6">
          <ActionBlock action={p.action} />
          {p.figures && <FiguresPanel f={p.figures} industry={p.industry} ownership={p.ownership} />}
          <HealthList items={p.health} />
          <div className="t-overline pt-2">Your purchases</div>
          {p.lots.map((lot) =>
            editing?.id === lot.id ? (
              <Card key={lot.id} className="p-5">
                <HoldingForm
                  owners={owners}
                  company={{ isin: p.isin, symbol: p.symbol, name: p.name }}
                  lot={lot}
                  onCancel={() => setEditing(null)}
                  onSaved={() => {
                    setEditing(null);
                    onChanged();
                  }}
                />
              </Card>
            ) : (
              <div key={lot.id} className="flex flex-wrap items-center gap-x-5 gap-y-2">
                <div className="min-w-0 flex-1">
                  <span className="font-semibold tabular-nums">
                    {lot.qty.toLocaleString("en-IN")} × {price(lot.buy_price)}
                  </span>
                  <span className="t-meta">
                    {lot.buy_date && ` · bought ${shortDate(lot.buy_date)} ${lot.buy_date.slice(0, 4)}`}
                    {lot.note && ` · ${lot.note}`}
                  </span>{" "}
                  {lot.owner && <Chip>{lot.owner}</Chip>}
                  <SplitNote lot={lot} onChanged={onChanged} />
                </div>
                {confirming === lot.id ? (
                  <div className="flex items-center gap-2 text-sm">
                    <span className="font-semibold">Delete this purchase?</span>
                    <button type="button" onClick={() => remove(lot.id)} className="rounded-md bg-down px-2.5 py-1 font-bold text-white">
                      Delete
                    </button>
                    <button type="button" onClick={() => setConfirming(null)} className="rounded-md px-2.5 py-1 font-semibold text-ink-2 hover:bg-surface">
                      Keep
                    </button>
                  </div>
                ) : (
                  <div className="flex items-center gap-1 text-sm font-semibold">
                    <button type="button" onClick={() => setEditing(lot)} className="rounded-md px-2.5 py-1 text-accent-ink hover:bg-surface">
                      Edit
                    </button>
                    <button type="button" onClick={() => setConfirming(lot.id)} className="rounded-md px-2.5 py-1 text-ink-3 hover:bg-surface hover:text-down">
                      Delete
                    </button>
                  </div>
                )}
              </div>
            ),
          )}
          {removeError && <p className="text-sm text-down">{removeError}</p>}
          <SalesBlock
            isin={p.isin}
            sales={p.sales}
            realised={p.realised_pnl}
            owners={owners}
            defaultOwner={p.lots[0]?.owner ?? null}
            onChanged={onChanged}
          />
        </div>
      )}
    </li>
  );
}

export default function PortfolioPage() {
  const [owner, setOwner] = useState("");
  const [adding, setAdding] = useState(false);
  const [dating, setDating] = useState(false);
  const [importing, setImporting] = useState(false);
  // bumped after every write; the API ignores it, it only makes useApi fetch again
  const [version, setVersion] = useState(0);
  const { data, error, loading, stale } = useApi<PortfolioResponse>(`/portfolio${qs({ owner, v: version })}`);
  const reload = () => setVersion((v) => v + 1);
  // opens A to Z by company, so a stock is always found in the same place
  const [sort, setSort] = useState<{ key: SortKey; desc: boolean }>({ key: "company", desc: false });
  const sortBy = (key: SortKey) =>
    setSort((cur) =>
      cur.key === key ? { key, desc: !cur.desc } : { key, desc: SORTS.find((c) => c.key === key)!.firstDesc },
    );
  const [sector, setSector] = useState<string | null>(null);
  const shown = (data?.positions ?? []).filter((p) => !sector || (p.industry ?? SECTOR_UNKNOWN) === sector);
  const t = data?.totals;
  const priceDate = data?.positions.find((p) => p.price_date)?.price_date;
  const undated = data?.positions.reduce((n, p) => n + p.lots.filter((l) => !l.buy_date).length, 0) ?? 0;

  return (
    <div className="space-y-8">
      <PageHeader
        title="Portfolio"
        subtitle="What the family holds, priced at the last closing price. Add each purchase with its quantity and buy price."
      >
        <div className="flex flex-wrap items-center gap-3">
          {/* the Risk page is sidebar-only, so phones reach it from here */}
          <Link
            href="/risk"
            className="inline-flex h-10 items-center rounded-lg border border-line bg-surface px-4 text-[0.9375rem] font-semibold text-ink-2 transition-colors hover:border-line-strong hover:text-ink"
          >
            Risk and outlook →
          </Link>
          {data && !importing && (
            <button
              type="button"
              onClick={() => setImporting(true)}
              className="inline-flex h-10 items-center rounded-lg border border-line bg-surface px-4 text-[0.9375rem] font-semibold text-ink-2 transition-colors hover:border-line-strong hover:text-ink"
            >
              Import from broker
            </button>
          )}
          {data && data.positions.length > 0 && !dating && (
            <button
              type="button"
              onClick={() => setDating(true)}
              className="inline-flex h-10 items-center rounded-lg border border-line bg-surface px-4 text-[0.9375rem] font-semibold text-ink-2 transition-colors hover:border-line-strong hover:text-ink"
            >
              {undated ? `Add buy dates (${undated} missing)` : "Buy dates"}
            </button>
          )}
          {!adding && (
            <button
              type="button"
              onClick={() => setAdding(true)}
              className="h-10 rounded-lg bg-accent px-5 text-[0.9375rem] font-bold text-on-accent transition-opacity hover:opacity-90"
            >
              + Add a stock
            </button>
          )}
        </div>
      </PageHeader>

      {importing && data && (
        <ImportPanel positions={data.positions} owners={data.owners} onClose={() => setImporting(false)} onSaved={reload} />
      )}

      {dating && data && (
        <BuyDatesPanel
          positions={[...data.positions, ...data.closed]}
          onClose={() => setDating(false)}
          onSaved={reload}
        />
      )}

      {adding && (
        <Card className="p-5 sm:p-6">
          <div className="mb-5">
            <SectionTitle>Add a purchase</SectionTitle>
          </div>
          <HoldingForm
            owners={data?.owners ?? []}
            onCancel={() => setAdding(false)}
            onSaved={() => {
              setAdding(false);
              reload();
            }}
          />
        </Card>
      )}

      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={3} />}

      {data && t && (
        <div className={`space-y-6 transition-opacity ${stale ? "opacity-50" : ""}`}>
          {data.owners.length > 0 && (
            <div className={`${segmentWrap} max-w-full overflow-x-auto`} role="group" aria-label="Whose holdings">
              {["", ...data.owners].map((o) => (
                <button key={o || "all"} type="button" aria-pressed={owner === o} onClick={() => { setOwner(o); setSector(null); }} className={`shrink-0 ${segmentBtn(owner === o)}`}>
                  {o || "Whole family"}
                </button>
              ))}
            </div>
          )}

          {data.positions.length === 0 ? (
            <Empty title="No holdings yet">
              Press “Add a stock”, pick the company, and enter how many shares you bought and at what price.
            </Empty>
          ) : (
            <>
              <Card className="grid grid-cols-2 lg:grid-cols-4 lg:divide-x lg:divide-line">
                <div className="p-5 sm:px-6">
                  <StatTile label="Worth today" value={rupees(t.value)} hint={priceDate ? `at the close on ${shortDate(priceDate)}` : undefined} />
                </div>
                <div className="p-5 sm:px-6">
                  <StatTile label="Money put in" value={rupees(t.invested)} hint={`${t.positions} compan${t.positions === 1 ? "y" : "ies"}`} />
                </div>
                <div className="p-5 sm:px-6">
                  <StatTile label="Profit / loss" value={signedRupees(t.pnl)} tone={tone(t.pnl)} hint={`${pct(t.pnl_pct, 2)} on what you paid`} />
                </div>
                <div className="p-5 sm:px-6">
                  <StatTile label="Last session" value={signedRupees(t.day_change)} tone={tone(t.day_change)} hint={`${pct(t.day_change_pct, 2)} in one day`} />
                </div>
              </Card>

              <ReturnsStrip data={data} />

              {t.unpriced_positions > 0 && (
                <p className="t-meta">
                  {t.unpriced_positions} holding{t.unpriced_positions === 1 ? "" : "s"} costing {rupees(t.unpriced_invested)}{" "}
                  {t.unpriced_positions === 1 ? "has" : "have"} no price on either exchange yet. They are left out of
                  “Worth today” and profit, not counted as zero.
                </p>
              )}

              <SectorPanel owner={owner} version={version} selected={sector} onSelect={setSector} />

              {sector && (
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[0.9375rem]">
                  <span>
                    Showing <strong>{sector}</strong>: {shown.length} of {data.positions.length} holdings
                  </span>
                  <button type="button" onClick={() => setSector(null)} className="font-semibold text-accent-ink hover:underline">
                    Show all
                  </button>
                </div>
              )}

              <Card className="overflow-hidden">
                {/* The gutters and padding must match PositionRow exactly, or the labels drift
                    away from the numbers underneath them. */}
                <div className={`t-overline hidden gap-x-5 border-b border-line bg-surface-2/60 px-5 py-3 sm:px-6 md:grid ${COLS}`}>
                  {SORT_COLUMNS.map((column) => (
                    // a column with two labels stacks them, because its two values are stacked:
                    // "Shares" sits over "10 shares" and "Avg price" over "avg 338.24"
                    <div key={column[0].key} className="flex min-w-0 flex-col items-start gap-y-0.5">
                      {column.map((c, n) => {
                        const on = sort.key === c.key;
                        return (
                          <button
                            key={c.key}
                            type="button"
                            onClick={() => sortBy(c.key)}
                            title={`Sort by ${c.hint}`}
                            aria-pressed={on}
                            aria-label={`Sort by ${c.hint}${on ? (sort.desc ? ", largest first" : ", smallest first") : ""}`}
                            className={`t-overline group flex max-w-full items-center gap-1 text-left transition-colors hover:text-ink ${
                              on ? "text-ink" : n > 0 ? "opacity-75" : ""
                            }`}
                          >
                            {c.label}
                            <span aria-hidden className={on ? "text-accent-ink" : "opacity-40 group-hover:opacity-100"}>
                              {on ? (sort.desc ? "↓" : "↑") : "↕"}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  ))}
                  <span />
                </div>
                <div className="flex items-center gap-2 border-b border-line bg-surface-2/60 px-5 py-2.5 md:hidden">
                  <label htmlFor="sort-by" className="t-overline">
                    Sort by
                  </label>
                  <select
                    id="sort-by"
                    value={sort.key}
                    onChange={(e) => sortBy(e.target.value as SortKey)}
                    className={`${controlClass} h-9 flex-1`}
                  >
                    {SORTS.map((c) => (
                      <option key={c.key} value={c.key}>
                        {c.hint[0].toUpperCase() + c.hint.slice(1)}
                      </option>
                    ))}
                  </select>
                  <button type="button" onClick={() => sortBy(sort.key)} aria-label="Reverse the order" className={`${controlClass} h-9 px-3`}>
                    {sort.desc ? "↓" : "↑"}
                  </button>
                </div>
                <ul className="divide-y divide-line">
                  {sortPositions(shown, sort.key, sort.desc).map((p) => (
                    <PositionRow key={p.isin} p={p} owners={data.owners} onChanged={reload} />
                  ))}
                </ul>
              </Card>

              <PerformancePanel owner={owner} version={version} />
            </>
          )}
        </div>
      )}

      <Honesty />
    </div>
  );
}
