"use client";

import { useState } from "react";
import { CardSkeletons, Empty, ErrorNote } from "@/components/States";
import { Card, Chip, PageHeader, SectionTitle, controlClass } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { api, qs } from "@/lib/api";
import { dateYear, isoDay, price, rupees, shortDate } from "@/lib/format";
import type { IpoApplication, IpoIssue, IpoPage } from "@/lib/types";

// IPOs from NSE's own lists: what is open, what is coming, and what just closed with its expected
// allotment day and the registrar's page to check it on. Below, the family's applications. Facts
// only: subscription is how many times the shares on offer were bid for, not a recommendation.

const times = (v: number | null) => (v === null ? "—" : `${v >= 10 ? v.toFixed(0) : v.toFixed(2)}×`);
const band = (i: IpoIssue) =>
  i.price_low === null ? "—" : i.price_low === i.price_high ? price(i.price_low) : `${price(i.price_low)}–${price(i.price_high)}`;

function IssueRow({ i, onApply }: { i: IpoIssue; onApply?: (i: IpoIssue) => void }) {
  return (
    <li className="grid gap-x-6 gap-y-2 px-5 py-4 sm:px-6 md:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.2fr)_auto] md:items-center">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <span className="t-symbol text-[0.9375rem]">{i.symbol}</span>
          {i.is_sme && <Chip title="SME issues have large lots and trade thinly after listing">SME</Chip>}
        </div>
        <div className="truncate text-[0.8125rem] text-ink-3" title={i.company}>
          {i.company}
        </div>
      </div>
      <div>
        <div className="t-overline">Price · lot</div>
        <div className="font-semibold tabular-nums">{band(i)}</div>
        <div className="t-meta">
          {i.lot_size ? `${i.lot_size} shares` : "lot not read"}
          {i.min_amount ? ` · min ${rupees(i.min_amount)}` : ""}
        </div>
      </div>
      <div>
        <div className="t-overline">{i.status === "upcoming" ? "Opens" : "Open"}</div>
        <div className="font-semibold">
          {i.issue_start ? shortDate(i.issue_start) : "—"} – {i.issue_end ? shortDate(i.issue_end) : "—"}
        </div>
        {i.status !== "upcoming" && (
          <div className="t-meta">
            subscribed {times(i.subscribed_times)}
            {i.retail_times !== null ? ` · retail ${times(i.retail_times)}` : ""}
          </div>
        )}
      </div>
      <div className="min-w-0">
        <div className="t-overline">Allotment · listing (expected)</div>
        <div className="font-semibold">
          {i.allotment_expected ? shortDate(i.allotment_expected) : "—"} · {i.listing_expected ? shortDate(i.listing_expected) : "—"}
        </div>
        <div className="t-meta truncate" title={i.registrar ?? undefined}>
          {i.registrar_link ? (
            <a href={i.registrar_link} target="_blank" rel="noreferrer" className="text-accent-ink hover:underline">
              Check allotment ({i.registrar?.split(" ")[0]}) ↗
            </a>
          ) : (
            (i.registrar ?? "registrar not known")
          )}
        </div>
      </div>
      <div className="md:text-right">
        {onApply && (
          <button type="button" onClick={() => onApply(i)} className="rounded-lg border border-line bg-surface px-3 py-1.5 text-[0.8125rem] font-semibold text-accent-ink hover:border-accent">
            I applied
          </button>
        )}
        {i.allotment_due && <span className="text-[0.8125rem] font-semibold text-warn-ink">allotment out</span>}
      </div>
    </li>
  );
}

function IssueList({ title, items, empty, onApply }: { title: string; items: IpoIssue[]; empty: string; onApply?: (i: IpoIssue) => void }) {
  return (
    <section className="space-y-4">
      <SectionTitle>{title}</SectionTitle>
      <Card className="overflow-hidden">
        {items.length ? (
          <ul className="divide-y divide-line">
            {items.map((i) => (
              <IssueRow key={`${i.symbol}-${i.series}`} i={i} onApply={onApply} />
            ))}
          </ul>
        ) : (
          <p className="t-meta px-5 py-4 sm:px-6">{empty}</p>
        )}
      </Card>
    </section>
  );
}

function ApplyForm({ issue, owners, onDone }: { issue: IpoIssue; owners: string[]; onDone: () => void }) {
  const [lots, setLots] = useState("1");
  const [px, setPx] = useState(String(issue.price_high ?? ""));
  const [day, setDay] = useState(isoDay(new Date()));
  const [owner, setOwner] = useState(owners[0] ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const shares = (Number(lots) || 0) * (issue.lot_size ?? 0);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await api("/ipo/applications", {
        method: "POST",
        body: JSON.stringify({ symbol: issue.symbol, series: issue.series, lots: Number(lots), price: Number(px), applied_on: day, owner: owner.trim() || null }),
      });
      onDone();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not save");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-3 p-5 sm:p-6">
      <h2 className="text-lg font-bold">Record an application · {issue.symbol}</h2>
      <p className="t-meta">Only what was applied for is kept. No bank, UPI or PAN details are asked for or stored.</p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="space-y-1">
          <span className="text-[0.8125rem] font-semibold text-ink-2">Lots</span>
          <input inputMode="numeric" value={lots} onChange={(e) => setLots(e.target.value)} className={`${controlClass} w-20`} />
        </label>
        <label className="space-y-1">
          <span className="text-[0.8125rem] font-semibold text-ink-2">Bid price</span>
          <input inputMode="decimal" value={px} onChange={(e) => setPx(e.target.value)} className={`${controlClass} w-28`} />
        </label>
        <label className="space-y-1">
          <span className="text-[0.8125rem] font-semibold text-ink-2">Applied on</span>
          <input type="date" max={isoDay(new Date())} value={day} onChange={(e) => setDay(e.target.value)} className={controlClass} />
        </label>
        <label className="space-y-1">
          <span className="text-[0.8125rem] font-semibold text-ink-2">Whose</span>
          <input list="ipo-owners" value={owner} onChange={(e) => setOwner(e.target.value)} maxLength={40} className={`${controlClass} w-32`} />
          <datalist id="ipo-owners">
            {owners.map((o) => (
              <option key={o} value={o} />
            ))}
          </datalist>
        </label>
        <button type="button" disabled={busy || !(Number(lots) >= 1) || !(Number(px) > 0)} onClick={save} className="h-10 rounded-lg bg-accent px-4 font-bold text-on-accent disabled:opacity-40">
          {busy ? "Saving…" : "Save"}
        </button>
        <button type="button" onClick={onDone} className="h-10 px-3 text-sm font-semibold text-ink-3 hover:text-ink">
          Cancel
        </button>
      </div>
      {shares > 0 && Number(px) > 0 && (
        <p className="text-sm text-ink-2">
          {shares.toLocaleString("en-IN")} shares · {rupees(shares * Number(px))} blocked until allotment
        </p>
      )}
      {error && <p className="text-sm text-down">{error}</p>}
    </Card>
  );
}

const OUTCOME: Record<IpoApplication["status"], string> = {
  applied: "Waiting for allotment",
  allotted: "Allotted",
  not_allotted: "Not allotted",
  withdrawn: "Withdrawn",
};

function Applications({ apps, onChanged }: { apps: IpoApplication[]; onChanged: () => void }) {
  const [error, setError] = useState<string | null>(null);
  async function outcome(a: IpoApplication, status: IpoApplication["status"]) {
    setError(null);
    let shares: number | null = null;
    if (status === "allotted") {
      shares = a.lot_size ? a.lot_size : null; // one lot is the usual retail allotment; edit later if more
    }
    try {
      await api(`/ipo/applications/${a.id}`, { method: "PUT", body: JSON.stringify({ status, allotted_shares: shares }) });
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "could not save");
    }
  }
  async function remove(a: IpoApplication) {
    await api(`/ipo/applications/${a.id}`, { method: "DELETE" }).catch(() => undefined);
    onChanged();
  }
  return (
    <section className="space-y-4">
      <SectionTitle>Your applications</SectionTitle>
      {apps.length === 0 ? (
        <Empty>Press “I applied” on an open issue to keep track of it here until the shares arrive or the money is released.</Empty>
      ) : (
        <Card className="overflow-hidden">
          <ul className="divide-y divide-line">
            {apps.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center gap-x-6 gap-y-2 px-5 py-4 sm:px-6">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="t-symbol">{a.symbol}</span>
                    {a.owner && <Chip>{a.owner}</Chip>}
                    <span className={`text-sm font-semibold ${a.status === "allotted" ? "text-up" : a.status === "not_allotted" ? "text-ink-3" : "text-warn-ink"}`}>
                      {OUTCOME[a.status]}
                      {a.status === "allotted" && a.allotted_shares ? ` · ${a.allotted_shares} shares` : ""}
                    </span>
                  </div>
                  <div className="t-meta">
                    {a.lots} lot{a.lots === 1 ? "" : "s"} at {price(a.price)} · applied {dateYear(a.applied_on)}
                    {a.issue?.allotment_expected && a.status === "applied" ? ` · allotment expected ${shortDate(a.issue.allotment_expected)}` : ""}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-sm font-semibold">
                  {a.issue?.registrar_link && (
                    <a href={a.issue.registrar_link} target="_blank" rel="noreferrer" className="rounded-md px-2.5 py-1 text-accent-ink hover:bg-surface-2">
                      Check ↗
                    </a>
                  )}
                  {a.status === "applied" && (
                    <>
                      <button type="button" onClick={() => outcome(a, "allotted")} className="rounded-md px-2.5 py-1 text-up hover:bg-surface-2">
                        Allotted
                      </button>
                      <button type="button" onClick={() => outcome(a, "not_allotted")} className="rounded-md px-2.5 py-1 text-ink-2 hover:bg-surface-2">
                        Not allotted
                      </button>
                    </>
                  )}
                  <button type="button" onClick={() => remove(a)} className="rounded-md px-2.5 py-1 text-ink-3 hover:bg-surface-2 hover:text-down">
                    Delete
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {error && <p className="text-sm text-down">{error}</p>}
    </section>
  );
}

export default function IpoPageView() {
  const [version, setVersion] = useState(0);
  const [applying, setApplying] = useState<IpoIssue | null>(null);
  const { data, error, loading } = useApi<IpoPage>(`/ipo${qs({ v: version })}`);
  const reload = () => setVersion((v) => v + 1);

  return (
    <div className="space-y-8">
      <PageHeader
        title="IPOs"
        subtitle="New issues from NSE's own lists, when allotment and listing are due, and where to check the allotment. Subscription shows demand, not quality."
      />
      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={2} />}
      {data && (
        <>
          {applying && (
            <ApplyForm
              issue={applying}
              owners={data.owners}
              onDone={() => {
                setApplying(null);
                reload();
              }}
            />
          )}
          <IssueList title="Open now" items={data.open} empty="No issue is open on NSE right now." onApply={setApplying} />
          <IssueList title="Coming up" items={data.upcoming} empty="NSE lists nothing upcoming yet." />
          <IssueList title="Closed recently" items={data.closed} empty="Nothing closed in the last two weeks." />
          <Applications apps={data.applications} onChanged={reload} />
          <p className="t-meta">
            Expected dates follow SEBI&apos;s T+3 timeline: allotment the working day after the issue closes, listing on the third; the
            registrar&apos;s notice decides. {data.last_refresh ? `NSE lists last read ${dateYear(data.last_refresh)}.` : ""}
          </p>
        </>
      )}
    </div>
  );
}
