"use client";

import { useState } from "react";
import { Card, controlClass } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { api } from "@/lib/api";
import { price } from "@/lib/format";
import type { BrokerChoice, ImportField, ImportPreview, ImportRowPreview, Position } from "@/lib/types";

// Import holdings from any broker's CSV. Pick the broker, pick the file, check which column is
// which, untick anything that should not come in, then add the rows or replace one owner's
// purchases with them. Nothing is written until "Import" is pressed; the columns chosen are
// remembered for that broker, so its next file maps itself.

const FIELD_LABEL: Record<ImportField, string> = {
  isin: "ISIN",
  symbol: "Symbol or code",
  name: "Company name",
  qty: "Quantity",
  price: "Average buy price",
  buy_date: "Buy date (optional)",
};
const FIELDS = Object.keys(FIELD_LABEL) as ImportField[];

const STATUS: Record<ImportRowPreview["status"], { label: string; cls: string }> = {
  ok: { label: "Ready", cls: "text-up" },
  unmatched: { label: "Not found", cls: "text-warn-ink" },
  bad: { label: "Incomplete", cls: "text-down" },
  skip: { label: "Skipped", cls: "text-ink-3" },
};

export function ImportPanel({
  positions,
  owners,
  onClose,
  onSaved,
}: {
  positions: Position[];
  owners: string[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const brokers = useApi<{ brokers: BrokerChoice[] }>("/portfolio/import/brokers").data?.brokers ?? [];
  const [broker, setBroker] = useState("");
  const [owner, setOwner] = useState(owners[0] ?? "");
  const [file, setFile] = useState<{ name: string; text: string } | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [excluded, setExcluded] = useState<Set<number>>(new Set());
  const [replace, setReplace] = useState(false);
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<{ added: number; removed: number } | null>(null);

  async function load(b: string, text: string, mapping: Record<string, string | null> | null) {
    if (!b || !text) return;
    setBusy(true);
    setError(null);
    try {
      const p = await api<ImportPreview>("/portfolio/import/preview", {
        method: "POST",
        body: JSON.stringify({ broker: b, text, mapping }),
      });
      setPreview(p);
      setExcluded(new Set());
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not read the file");
    } finally {
      setBusy(false);
    }
  }

  async function pickFile(f: File | undefined) {
    if (!f) return;
    const text = await f.text();
    setFile({ name: f.name, text });
    setDone(null);
    load(broker, text, null);
  }

  const ready = (preview?.rows ?? []).filter((r) => r.status === "ok" && !excluded.has(r.line));
  const tag = owner.trim();
  const existing = positions.reduce((n, p) => n + p.lots.filter((l) => (l.owner ?? "") === tag).length, 0);

  async function doImport() {
    if (!preview) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api<{ added: number; removed: number }>("/portfolio/import", {
        method: "POST",
        body: JSON.stringify({
          broker,
          owner: tag || null,
          replace,
          rows: ready.map((r) => ({ isin: r.isin, qty: r.qty, buy_price: r.buy_price, buy_date: r.buy_date })),
          headers: preview.headers,
          mapping: preview.mapping,
        }),
      });
      setDone(res);
      setPreview(null);
      setFile(null);
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not import");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4 sm:px-6">
        <div>
          <h2 className="text-lg font-bold">Import from a broker</h2>
          <p className="mt-1 max-w-2xl text-sm leading-relaxed text-ink-2">
            Download the holdings report from your broker as a CSV file (an Excel file can be saved as CSV), then choose it here.
            Nothing is saved until you press Import.
          </p>
        </div>
        <button type="button" onClick={onClose} className="text-sm font-semibold text-ink-3 hover:text-ink">
          Close
        </button>
      </div>

      <div className="grid gap-4 px-5 py-4 sm:grid-cols-3 sm:px-6">
        <label className="space-y-1.5">
          <span className="t-overline">1 · Broker</span>
          <select
            value={broker}
            onChange={(e) => {
              setBroker(e.target.value);
              if (file) load(e.target.value, file.text, null);
            }}
            className={`${controlClass} w-full`}
          >
            <option value="">Choose…</option>
            {brokers.map((b) => (
              <option key={b.key} value={b.key}>
                {b.label}
                {b.remembered ? " · columns remembered" : ""}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1.5">
          <span className="t-overline">2 · Whose holdings</span>
          <input
            list="import-owners"
            value={owner}
            onChange={(e) => setOwner(e.target.value)}
            placeholder="e.g. Papa"
            maxLength={40}
            className={`${controlClass} w-full`}
          />
          <datalist id="import-owners">
            {owners.map((o) => (
              <option key={o} value={o} />
            ))}
          </datalist>
        </label>
        <label className="space-y-1.5">
          <span className="t-overline">3 · File</span>
          <input
            type="file"
            accept=".csv,.txt,text/csv"
            disabled={!broker}
            onChange={(e) => pickFile(e.target.files?.[0])}
            className="block w-full text-sm text-ink-2 file:mr-3 file:h-10 file:rounded-lg file:border file:border-line file:bg-surface file:px-3 file:font-semibold disabled:opacity-50"
          />
          {!broker && <span className="t-meta">choose the broker first</span>}
        </label>
      </div>

      {error && <p className="px-5 pb-3 text-sm text-down sm:px-6">{error}</p>}
      {done && (
        <p className="px-5 pb-4 text-sm font-semibold text-up sm:px-6">
          Imported {done.added} purchase{done.added === 1 ? "" : "s"}
          {done.removed ? `, replacing ${done.removed} old one${done.removed === 1 ? "" : "s"}` : ""}.
        </p>
      )}

      {preview && (
        <>
          <div className="border-t border-line px-5 py-4 sm:px-6">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h3 className="t-overline">4 · Which column is which</h3>
              <span className="t-meta">
                {preview.mapping_source === "remembered"
                  ? "remembered from your last import from this broker"
                  : preview.mapping_source === "yours"
                    ? "as you set them"
                    : `guessed from the column names (header on line ${preview.header_line})`}
              </span>
            </div>
            <div className="mt-3 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              {FIELDS.map((f) => (
                <label key={f} className="space-y-1">
                  <span className="text-[0.8125rem] font-semibold text-ink-2">{FIELD_LABEL[f]}</span>
                  <select
                    value={preview.mapping[f] ?? ""}
                    onChange={(e) => load(broker, file!.text, { ...preview.mapping, [f]: e.target.value || null })}
                    className={`${controlClass} h-9 w-full text-sm`}
                  >
                    <option value="">— none —</option>
                    {preview.headers.map((h, i) => (
                      <option key={`${h}-${i}`} value={h}>
                        {h || `(column ${i + 1})`}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
            <p className="t-meta mt-2">A company is found by its ISIN, else its symbol or BSE code, else its exact name.</p>
          </div>

          <div className="max-h-[26rem] overflow-auto border-t border-line">
            <table className="w-full text-left text-sm">
              <thead className="t-overline sticky top-0 bg-surface-2">
                <tr>
                  <th className="px-4 py-2 font-[inherit]" />
                  <th className="px-4 py-2 font-[inherit]">In the file</th>
                  <th className="px-4 py-2 font-[inherit]">Company found</th>
                  <th className="px-4 py-2 text-right font-[inherit]">Qty</th>
                  <th className="px-4 py-2 text-right font-[inherit]">Avg price</th>
                  <th className="px-4 py-2 font-[inherit]">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {preview.rows.map((r) => (
                  <tr key={r.line} className={r.status === "skip" ? "opacity-60" : ""}>
                    <td className="px-4 py-2">
                      {r.status === "ok" && (
                        <input
                          type="checkbox"
                          checked={!excluded.has(r.line)}
                          aria-label={`Import line ${r.line}`}
                          onChange={() =>
                            setExcluded((s) => {
                              const n = new Set(s);
                              if (n.has(r.line)) n.delete(r.line);
                              else n.add(r.line);
                              return n;
                            })
                          }
                        />
                      )}
                    </td>
                    <td className="px-4 py-2">
                      <div className="font-medium">{r.given}</div>
                      {r.given_name && r.given_name !== r.given && <div className="text-[0.75rem] text-ink-3">{r.given_name}</div>}
                    </td>
                    <td className="px-4 py-2">
                      {r.symbol ? (
                        <>
                          <span className="t-symbol">{r.symbol}</span>
                          <div className="text-[0.75rem] text-ink-3">
                            {r.name} · by {r.matched_by}
                          </div>
                        </>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-4 py-2 text-right tabular-nums">{r.qty ?? "—"}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{r.buy_price ? price(r.buy_price) : "—"}</td>
                    <td className="px-4 py-2">
                      <span className={`font-semibold ${STATUS[r.status].cls}`}>{STATUS[r.status].label}</span>
                      {r.problem && <div className="text-[0.75rem] text-ink-3">{r.problem}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="space-y-3 border-t border-line bg-surface-2/60 px-5 py-4 sm:px-6">
            <p className="text-sm text-ink-2">
              <strong className="text-ink">{ready.length}</strong> ready to import
              {preview.counts.unmatched ? ` · ${preview.counts.unmatched} company not found (add those by hand)` : ""}
              {preview.counts.bad ? ` · ${preview.counts.bad} incomplete` : ""}
              {preview.counts.skip ? ` · ${preview.counts.skip} skipped` : ""}
            </p>
            <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
              <label className="flex items-center gap-2">
                <input type="radio" checked={!replace} onChange={() => setReplace(false)} />
                Add to the existing holdings
              </label>
              <label className="flex items-center gap-2">
                <input type="radio" checked={replace} onChange={() => setReplace(true)} />
                Replace {tag ? `${tag}'s` : "the untagged"} {existing} purchase{existing === 1 ? "" : "s"} with these
              </label>
            </div>
            {replace && existing > 0 && (
              <label className="flex items-start gap-2 rounded-lg bg-warn-wash px-3 py-2 text-sm text-warn-ink">
                <input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} className="mt-0.5" />
                <span>
                  I understand the {existing} purchase{existing === 1 ? "" : "s"} tagged {tag ? `“${tag}”` : "with no owner"} will be removed,
                  including any buy dates entered for them.
                </span>
              </label>
            )}
            <div className="flex justify-end">
              <button
                type="button"
                disabled={busy || !ready.length || (replace && existing > 0 && !sure)}
                onClick={doImport}
                className="h-10 rounded-lg bg-accent px-5 text-[0.9375rem] font-bold text-on-accent transition-opacity hover:opacity-90 disabled:opacity-40"
              >
                {busy ? "Working…" : `Import ${ready.length}`}
              </button>
            </div>
          </div>
        </>
      )}
    </Card>
  );
}
