"use client";

import { useState } from "react";
import { Card, controlClass } from "@/components/ui";
import { api } from "@/lib/api";
import { price } from "@/lib/format";
import type { Position } from "@/lib/types";

// Buy dates for many purchases on one screen. A month and year is enough: it is saved as the
// 15th, the middle of the month, so the error is at most about two weeks either way. Only the
// rows that were changed are sent, so an exact date entered elsewhere is never rounded off.

const MID_MONTH = "15";

/** "2024-03-15" -> "2024-03" for the month box. */
const toMonth = (iso: string | null) => (iso ? iso.slice(0, 7) : "");
const thisMonth = () => new Date().toISOString().slice(0, 7);

interface Row {
  id: number;
  symbol: string;
  owner: string | null;
  qty: number;
  buyPrice: number;
  date: string | null;
}

export function BuyDatesPanel({
  positions,
  onClose,
  onSaved,
}: {
  positions: Pick<Position, "symbol" | "name" | "lots">[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const rows: Row[] = positions
    .flatMap((p) =>
      p.lots.map((l) => ({ id: l.id, symbol: p.symbol ?? p.name, owner: l.owner, qty: l.qty, buyPrice: l.buy_price, date: l.buy_date })),
    )
    // the ones still missing a date first, then A to Z
    .sort((a, b) => Number(a.date !== null) - Number(b.date !== null) || a.symbol.localeCompare(b.symbol));
  const missing = rows.filter((r) => !r.date).length;
  const [months, setMonths] = useState<Record<number, string>>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const changed = Object.entries(months).filter(([id, m]) => m !== toMonth(rows.find((r) => r.id === Number(id))?.date ?? null));

  async function save() {
    setSaving(true);
    setError(null);
    try {
      await api("/portfolio/holdings/dates", {
        method: "PATCH",
        body: JSON.stringify({ dates: changed.map(([id, m]) => ({ id: Number(id), buy_date: m ? `${m}-${MID_MONTH}` : null })) }),
      });
      setMonths({});
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not save");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4 sm:px-6">
        <div>
          <h2 className="text-lg font-bold">Add buy dates</h2>
          <p className="mt-1 max-w-2xl text-sm leading-relaxed text-ink-2">
            {missing} of {rows.length} purchases have no date. The month and year is enough; it is saved as the 15th. With dates,
            the page can show what the family really made over time and compare each purchase with the same money in the Nifty
            fund.
          </p>
        </div>
        <button type="button" onClick={onClose} className="text-sm font-semibold text-ink-3 hover:text-ink">
          Close
        </button>
      </div>
      <ul className="max-h-[28rem] divide-y divide-line overflow-y-auto">
        {rows.map((r) => {
          const value = months[r.id] ?? toMonth(r.date);
          const edited = r.id in months && months[r.id] !== toMonth(r.date);
          return (
            <li key={r.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-5 py-2.5 sm:px-6">
              <div className="min-w-0">
                <span className="t-symbol text-[0.9375rem]">{r.symbol}</span>
                <span className="ml-2 text-[0.8125rem] text-ink-3">
                  {r.qty} at {price(r.buyPrice)}
                  {r.owner ? ` · ${r.owner}` : ""}
                </span>
              </div>
              <input
                type="month"
                max={thisMonth()}
                value={value}
                onChange={(e) => setMonths((m) => ({ ...m, [r.id]: e.target.value }))}
                aria-label={`Month ${r.symbol} was bought`}
                className={`${controlClass} h-9 w-44 ${edited ? "border-accent" : ""}`}
              />
            </li>
          );
        })}
      </ul>
      <div className="flex flex-wrap items-center justify-end gap-3 border-t border-line bg-surface-2/60 px-5 py-3 sm:px-6">
        {error && <span className="text-sm text-down">{error}</span>}
        <span className="t-meta">{changed.length ? `${changed.length} changed` : "nothing changed yet"}</span>
        <button
          type="button"
          disabled={!changed.length || saving}
          onClick={save}
          className="h-10 rounded-lg bg-accent px-5 text-[0.9375rem] font-bold text-on-accent transition-opacity hover:opacity-90 disabled:opacity-40"
        >
          {saving ? "Saving…" : "Save dates"}
        </button>
      </div>
    </Card>
  );
}
