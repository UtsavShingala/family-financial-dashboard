"use client";

import { useState } from "react";
import { Chip, controlClass } from "@/components/ui";
import { api } from "@/lib/api";
import { isoDay, price, shortDate, signedRupees } from "@/lib/format";
import type { SaleRow } from "@/lib/types";

// Sales of one company: the list, the profit they realised, and a form to record one. A sale is
// matched against the purchases oldest first (FIFO), on the server, which refuses a sale larger
// than what that owner held.

export function SalesBlock({
  isin,
  sales,
  realised,
  owners,
  defaultOwner,
  onChanged,
}: {
  isin: string;
  sales: SaleRow[];
  realised: number | null;
  owners: string[];
  defaultOwner: string | null;
  onChanged: () => void;
}) {
  const [adding, setAdding] = useState(false);
  const [qty, setQty] = useState("");
  const [px, setPx] = useState("");
  const [day, setDay] = useState(isoDay(new Date()));
  const [owner, setOwner] = useState(defaultOwner ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState<number | null>(null);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await api("/portfolio/sales", {
        method: "POST",
        body: JSON.stringify({ isin, qty: Number(qty), price: Number(px), sold_on: day, owner: owner.trim() || null }),
      });
      setAdding(false);
      setQty("");
      setPx("");
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not save the sale");
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: number) {
    try {
      await api(`/portfolio/sales/${id}`, { method: "DELETE" });
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not delete the sale");
    } finally {
      setConfirming(null);
    }
  }

  const valid = Number(qty) > 0 && Number(px) > 0 && !!day;

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2 pt-2">
        <div className="t-overline">Your sales</div>
        {realised !== null && (
          <span className="text-sm">
            Profit realised: <strong className={realised >= 0 ? "text-up" : "text-down"}>{signedRupees(realised)}</strong>
          </span>
        )}
      </div>
      {sales.map((x) => (
        <div key={x.id} className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <div className="min-w-0 flex-1">
            <span className="font-semibold tabular-nums">
              {x.qty.toLocaleString("en-IN")} sold at {price(x.price)}
            </span>
            <span className="t-meta">
              {" "}
              · {shortDate(x.sold_on)} {x.sold_on.slice(0, 4)}
              {x.note && ` · ${x.note}`}
            </span>{" "}
            {x.owner && <Chip>{x.owner}</Chip>}
          </div>
          {confirming === x.id ? (
            <div className="flex items-center gap-2 text-sm">
              <span className="font-semibold">Delete this sale?</span>
              <button type="button" onClick={() => remove(x.id)} className="rounded-md bg-down px-2.5 py-1 font-bold text-white">
                Delete
              </button>
              <button type="button" onClick={() => setConfirming(null)} className="rounded-md px-2.5 py-1 font-semibold text-ink-2 hover:bg-surface">
                Keep
              </button>
            </div>
          ) : (
            <button type="button" onClick={() => setConfirming(x.id)} className="rounded-md px-2.5 py-1 text-sm font-semibold text-ink-3 hover:bg-surface hover:text-down">
              Delete
            </button>
          )}
        </div>
      ))}
      {!sales.length && !adding && <p className="t-meta">No sales recorded.</p>}
      {adding ? (
        <div className="flex flex-wrap items-end gap-3 rounded-xl border border-line bg-surface p-4">
          <label className="space-y-1">
            <span className="text-[0.8125rem] font-semibold text-ink-2">Shares sold</span>
            <input inputMode="decimal" value={qty} onChange={(e) => setQty(e.target.value)} className={`${controlClass} w-28`} />
          </label>
          <label className="space-y-1">
            <span className="text-[0.8125rem] font-semibold text-ink-2">Sale price</span>
            <input inputMode="decimal" value={px} onChange={(e) => setPx(e.target.value)} className={`${controlClass} w-32`} />
          </label>
          <label className="space-y-1">
            <span className="text-[0.8125rem] font-semibold text-ink-2">Date</span>
            <input type="date" max={isoDay(new Date())} value={day} onChange={(e) => setDay(e.target.value)} className={controlClass} />
          </label>
          {owners.length > 0 && (
            <label className="space-y-1">
              <span className="text-[0.8125rem] font-semibold text-ink-2">Whose shares</span>
              <select value={owner} onChange={(e) => setOwner(e.target.value)} className={controlClass}>
                <option value="">untagged</option>
                {owners.map((o) => (
                  <option key={o} value={o}>
                    {o}
                  </option>
                ))}
              </select>
            </label>
          )}
          <button
            type="button"
            disabled={!valid || busy}
            onClick={save}
            className="h-10 rounded-lg bg-accent px-4 text-[0.9375rem] font-bold text-on-accent disabled:opacity-40"
          >
            {busy ? "Saving…" : "Save sale"}
          </button>
          <button type="button" onClick={() => setAdding(false)} className="h-10 px-3 text-sm font-semibold text-ink-3 hover:text-ink">
            Cancel
          </button>
        </div>
      ) : (
        <button type="button" onClick={() => setAdding(true)} className="text-sm font-semibold text-accent-ink hover:underline">
          + Record a sale
        </button>
      )}
      {error && <p className="text-sm text-down">{error}</p>}
    </div>
  );
}
