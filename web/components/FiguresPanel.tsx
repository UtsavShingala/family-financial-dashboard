import { OwnershipLine } from "@/components/OwnershipLine";
import { crore } from "@/lib/format";
import type { Figures, Ownership } from "@/lib/types";

// What the company earns and what the market pays for it. Every number is stated with what it
// means in words, because "P/E 53" tells a family nothing on its own.

function Item({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="min-w-0">
      <div className="t-overline">{label}</div>
      <div className="mt-0.5 text-[0.9375rem] font-bold tabular-nums">{value}</div>
      {note && <div className="t-meta mt-0.5 leading-snug">{note}</div>}
    </div>
  );
}

const one = (v: number | null | undefined, suffix = "") =>
  v === null || v === undefined ? "—" : `${v.toFixed(1)}${suffix}`;

export function FiguresPanel({
  f,
  industry,
  ownership,
}: {
  f: Figures;
  industry: string | null;
  ownership?: Ownership | null;
}) {
  const loss = f.eps !== null && f.eps <= 0;
  const peNote = loss
    ? "it is making a loss, so this means nothing"
    : f.industry_pe && f.industry_n >= 5
      ? `${industry ?? "its industry"}: ${f.industry_pe.toFixed(0)} (${f.industry_n} companies)`
      : "no industry comparison yet";
  return (
    <div className="rounded-xl border border-line bg-surface p-4 sm:p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="t-overline">The company&apos;s figures</span>
        <span className="t-meta">
          {f.basis === "consolidated" ? "group accounts" : "the company alone"} · last twelve months · {f.source === "NSE" ? "NSE results" : "BSE"}
        </span>
      </div>
      <div className="mt-3 grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3 lg:grid-cols-6">
        <Item
          label="Price / earnings"
          value={loss || !f.pe ? "—" : f.pe.toFixed(1)}
          note={peNote}
        />
        <Item
          label="Earns per share"
          value={f.eps === null ? "—" : `₹${f.eps.toFixed(2)}`}
          note={loss ? "a loss per share" : "over the last year"}
        />
        <Item label="Price / book" value={one(f.pb)} note="against what it owns" />
        <Item
          label="Return on equity"
          value={one(f.roe, "%")}
          note={f.roe_as_of ? `as of ${f.roe_as_of.slice(8, 10)}/${f.roe_as_of.slice(5, 7)}/${f.roe_as_of.slice(0, 4)}: quarterly filings carry no equity` : "earned on shareholders' money"}
        />
        <Item label="Profit margin" value={one(f.npm, "%")} note={`operating ${one(f.opm, "%")}`} />
        <Item label="Market value" value={f.mcap_cr ? crore(f.mcap_cr) : "—"} note="the whole company" />
      </div>
      {ownership && <OwnershipLine o={ownership} />}
      <p className="t-meta mt-3">
        {f.source === "NSE" ? "Figures from the company’s last four quarterly results filed with NSE" : "BSE’s own figures from the last four quarters"}. They say what the company has earned, not what it will
        earn, and they are one input to the status beside them — never the whole story.
      </p>
    </div>
  );
}
