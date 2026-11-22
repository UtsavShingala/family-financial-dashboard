"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { dateYear, price } from "@/lib/format";
import type { Lot } from "@/lib/types";

// Shown under a purchase when a split or bonus happened after it was bought. Nothing changes until
// the person presses Adjust, because only they know whether they typed the shares bought then or
// held now. A split read from prices only (no exchange record for that day) also needs a tick:
// a demerger can look like a split in the prices.

export function SplitNote({ lot, onChanged }: { lot: Lot; onChanged: () => void }) {
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const s = lot.split;
  if (!s) return null;

  async function adjust() {
    setBusy(true);
    setError(null);
    try {
      await api(`/portfolio/holdings/${lot.id}/adjust-splits`, {
        method: "POST",
        body: JSON.stringify({ include_unconfirmed: !s!.confirmed && sure }),
      });
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not adjust");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-1.5 space-y-2 rounded-lg bg-warn-wash px-3 py-2 text-[0.8125rem] text-warn-ink">
      <p>
        <strong>Since you bought:</strong>{" "}
        {s.events.map((e) => `${e.what} on ${dateYear(e.date)}${e.confirmed ? "" : " (from prices only)"}`).join("; ")}. If{" "}
        {lot.qty.toLocaleString("en-IN")} is the number you bought then, you now hold{" "}
        <strong>{s.new_qty.toLocaleString("en-IN")}</strong> at <strong>{price(s.new_price)}</strong>, and the profit shown is wrong until
        this is adjusted.
      </p>
      {!s.confirmed && (
        <label className="flex items-start gap-2">
          <input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} className="mt-0.5" />
          <span>
            The exchange&apos;s record does not reach back to this day, and a demerger can look like a split in the prices. I have
            checked the company&apos;s announcement and it was a split or bonus.
          </span>
        </label>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          disabled={busy || (!s.confirmed && !sure)}
          onClick={adjust}
          className="rounded-md bg-warn-ink px-3 py-1 font-bold text-surface disabled:opacity-40"
        >
          {busy ? "Adjusting…" : `Adjust to ${s.new_qty.toLocaleString("en-IN")} shares`}
        </button>
        <span>The money you paid stays the same.</span>
      </div>
      {error && <p className="text-down">{error}</p>}
    </div>
  );
}
