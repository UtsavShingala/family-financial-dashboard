"use client";

import { useRef, useState } from "react";
import { controlClass } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { api, ApiError, qs } from "@/lib/api";
import { crore, isoDay } from "@/lib/format";
import type { Lot, SearchResult } from "@/lib/types";

interface Company {
  isin: string;
  symbol: string | null;
  name: string;
}

const label = "t-overline mb-1.5 block";
const field = `${controlClass} w-full`;

/**
 * Add a purchase, or edit one. When editing, the company is fixed: a wrong company is fixed by
 * deleting the row, so a typo can never silently move money from one stock to another.
 */
export function HoldingForm({
  owners,
  company: fixedCompany,
  lot,
  onSaved,
  onCancel,
}: {
  owners: string[];
  company?: Company;
  lot?: Lot;
  onSaved: () => void;
  onCancel: () => void;
}) {
  const [company, setCompany] = useState<Company | null>(fixedCompany ?? null);
  const [typed, setTyped] = useState("");
  const [query, setQuery] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [qty, setQty] = useState(lot ? String(lot.qty) : "");
  const [buyPrice, setBuyPrice] = useState(lot ? String(lot.buy_price) : "");
  const [buyDate, setBuyDate] = useState(lot?.buy_date ?? "");
  const [owner, setOwner] = useState(lot?.owner ?? "");
  const [note, setNote] = useState(lot?.note ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const found = useApi<{ results: SearchResult[] }>(
    !company && query.length >= 2 ? `/search${qs({ q: query })}` : null,
  );
  const cost = Number(qty) * Number(buyPrice);
  const ready = !!company && Number(qty) > 0 && Number(buyPrice) > 0;

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!ready || !company) return;
    setBusy(true);
    setError(null);
    const body = {
      qty: Number(qty),
      buy_price: Number(buyPrice),
      buy_date: buyDate || null,
      owner: owner.trim() || null,
      note: note.trim() || null,
    };
    try {
      if (lot) await api(`/portfolio/holdings/${lot.id}`, { method: "PUT", body: JSON.stringify(body) });
      else await api("/portfolio/holdings", { method: "POST", body: JSON.stringify({ ...body, isin: company.isin }) });
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? String(err.message) : "Could not reach the server");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save} className="space-y-5">
      <div>
        <span className={label}>Company</span>
        {company ? (
          <div className="flex items-center justify-between gap-3 rounded-lg border border-line bg-surface-2 px-3.5 py-2.5">
            <div className="min-w-0">
              <span className="font-bold">{company.symbol ?? company.isin}</span>{" "}
              <span className="t-name">{company.name}</span>
            </div>
            {!fixedCompany && (
              <button type="button" onClick={() => setCompany(null)} className="shrink-0 text-sm font-semibold text-accent-ink hover:underline">
                Change
              </button>
            )}
          </div>
        ) : (
          <div className="relative">
            <input
              value={typed}
              onChange={(e) => {
                const v = e.target.value;
                setTyped(v);
                if (timer.current) clearTimeout(timer.current);
                timer.current = setTimeout(() => setQuery(v.trim()), 250);
              }}
              placeholder="Type a name or symbol, e.g. Reliance"
              aria-label="Search for the company"
              autoFocus
              className={field}
            />
            {query.length >= 2 && (
              <ul className="absolute inset-x-0 top-full z-10 mt-1 max-h-72 overflow-auto rounded-xl border border-line bg-surface shadow-card">
                {found.loading && <li className="t-meta px-3.5 py-3">Searching…</li>}
                {found.data?.results.length === 0 && <li className="t-meta px-3.5 py-3">No company matches that.</li>}
                {found.data?.results.slice(0, 8).map((r) => (
                  <li key={r.isin}>
                    <button
                      type="button"
                      onClick={() => setCompany({ isin: r.isin, symbol: r.symbol, name: r.name })}
                      className="flex w-full items-baseline gap-2.5 px-3.5 py-2.5 text-left transition-colors hover:bg-surface-2"
                    >
                      <span className="font-bold">{r.symbol ?? r.isin}</span>
                      <span className="t-name min-w-0 flex-1 truncate">{r.name}</span>
                      <span className="t-meta shrink-0 tabular-nums">{r.has_prices ? crore(r.mcap_cr) : "no price data"}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <label>
          <span className={label}>Quantity</span>
          <input type="number" inputMode="decimal" min="0" step="any" value={qty} onChange={(e) => setQty(e.target.value)} placeholder="10" className={field} />
        </label>
        <label>
          <span className={label}>Buy price per share (₹)</span>
          <input type="number" inputMode="decimal" min="0" step="any" value={buyPrice} onChange={(e) => setBuyPrice(e.target.value)} placeholder="1250.50" className={field} />
        </label>
        <label>
          <span className={label}>Bought on (optional)</span>
          <input type="date" max={isoDay(new Date())} value={buyDate} onChange={(e) => setBuyDate(e.target.value)} className={field} />
        </label>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <label>
          <span className={label}>Whose is it (optional)</span>
          <input list="holding-owners" value={owner} maxLength={40} onChange={(e) => setOwner(e.target.value)} placeholder="Papa" className={field} />
          <datalist id="holding-owners">
            {owners.map((o) => (
              <option key={o} value={o} />
            ))}
          </datalist>
        </label>
        <label className="sm:col-span-2">
          <span className={label}>Note (optional)</span>
          <input value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} placeholder="Zerodha, long term" className={field} />
        </label>
      </div>

      {error && (
        <p role="alert" className="text-sm font-semibold text-down">
          {error}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="submit"
          disabled={!ready || busy}
          className="h-10 rounded-lg bg-accent px-5 text-[0.9375rem] font-bold text-on-accent transition-opacity hover:opacity-90 disabled:opacity-50"
        >
          {busy ? "Saving…" : lot ? "Save changes" : "Add to portfolio"}
        </button>
        <button type="button" onClick={onCancel} className="h-10 rounded-lg px-4 text-[0.9375rem] font-semibold text-ink-2 hover:bg-surface-2">
          Cancel
        </button>
        {cost > 0 && (
          <span className="t-meta ml-auto">
            Cost: <span className="font-bold text-ink">₹{cost.toLocaleString("en-IN", { maximumFractionDigits: 0 })}</span>
          </span>
        )}
      </div>
    </form>
  );
}
