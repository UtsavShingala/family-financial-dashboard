"use client";

import { AlertTriangle, Info } from "@/components/Icons";
import { CardSkeletons, ErrorNote } from "@/components/States";
import { Card, PageHeader, SectionTitle } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { timeOf, shortDate } from "@/lib/format";
import type { StatusFinding, StatusResponse } from "@/lib/types";

// A check's state is a status, so it ships as an icon and a word, never colour alone.
const STATE = {
  ok: { word: "Fine", box: "bg-accent-wash text-accent-ink" },
  warn: { word: "Look at", box: "bg-warn-wash text-warn-ink" },
  fail: { word: "Problem", box: "bg-[var(--warn-ink)] text-white" },
} as const;

const JOB_NAMES: Record<string, string> = {
  bse_sweep: "Filing sweep (BSE)",
  eod: "Daily prices (NSE)",
  instruments: "Company list",
  holidays: "Market holidays",
  board_meetings: "Board meetings",
  corporate_actions: "Dividends, splits, bonuses",
  deals: "Bulk and block deals",
  amfi: "Mutual fund NAVs",
  rss: "News",
  reconcile: "Reconcile with the exchanges",
  outcomes: "What happened after each filing",
  backup: "Database backup",
  doctor: "Data checks",
  backfill_prices: "Price history download",
};

function Tick({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.25" strokeLinecap="round" strokeLinejoin="round" aria-hidden className={`shrink-0 ${className}`}>
      <path d="m5 12.5 4.5 4.5L19 7.5" />
    </svg>
  );
}

function FindingRow({ f }: { f: StatusFinding }) {
  const s = STATE[f.status];
  return (
    <li className="flex items-start gap-4 px-5 py-4 sm:px-6">
      <span className={`mt-0.5 inline-flex w-[5.5rem] shrink-0 items-center gap-1 rounded-md px-2 py-0.5 text-xs font-semibold ${s.box}`}>
        {f.status === "ok" ? <Tick className="h-3.5 w-3.5" /> : <AlertTriangle className="h-3.5 w-3.5" />}
        {s.word}
      </span>
      <div className="min-w-0">
        <div className="font-semibold">{f.title}</div>
        <p className="mt-0.5 text-sm leading-relaxed text-ink-2">{f.detail}</p>
      </div>
    </li>
  );
}

export default function StatusPage() {
  const { data, error, loading } = useApi<StatusResponse>("/status");
  // problems first, then things to look at, then what is fine
  const order = { fail: 0, warn: 1, ok: 2 } as const;
  const findings = [...(data?.findings ?? [])].sort((a, b) => order[a.status] - order[b.status]);
  const headline =
    data?.status === "ok"
      ? "Everything checks out"
      : data?.status === "warn"
        ? "Working, with something to look at"
        : "Something is wrong with the data";

  return (
    <div className="space-y-8">
      <PageHeader
        title="Status"
        subtitle="Can the numbers on the other pages be trusted right now? These checks run on their own every night and whenever you open this page."
      />
      {error && <ErrorNote message={error} />}
      {loading && <CardSkeletons count={2} />}

      {data && (
        <>
          <Card className="flex flex-wrap items-center gap-x-6 gap-y-2 p-5 sm:p-6">
            <div className="t-figure-md">{headline}</div>
            <div className="t-meta">
              {data.ok} fine · {data.warn} to look at · {data.fail} problem{data.fail === 1 ? "" : "s"} · checked{" "}
              {timeOf(data.checked_at)}
            </div>
          </Card>

          <section className="space-y-4">
            <SectionTitle>Data checks</SectionTitle>
            <Card className="overflow-hidden">
              <ul className="divide-y divide-line">
                {findings.map((f) => (
                  <FindingRow key={f.check} f={f} />
                ))}
              </ul>
            </Card>
          </section>

          <section className="space-y-4">
            <SectionTitle aside={<span className="t-meta">the last run of each</span>}>Background jobs</SectionTitle>
            <Card className="overflow-x-auto">
              <table className="w-full min-w-[36rem] text-left text-sm">
                <thead className="t-overline border-b border-line bg-surface-2/60">
                  <tr>
                    <th className="px-5 py-3 font-[inherit]">Job</th>
                    <th className="px-5 py-3 font-[inherit]">Result</th>
                    <th className="px-5 py-3 font-[inherit]">When</th>
                    <th className="px-5 py-3 font-[inherit]">What it did</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.jobs.map((j) => {
                    const at = j.finished_at ?? j.started_at;
                    return (
                      <tr key={j.job}>
                        <td className="px-5 py-3 font-semibold">{JOB_NAMES[j.job] ?? j.job}</td>
                        <td className="px-5 py-3">
                          {j.ok === false ? (
                            <span className="inline-flex items-center gap-1 font-bold text-warn-ink">
                              <AlertTriangle className="h-3.5 w-3.5" /> Failed
                            </span>
                          ) : j.ok === null ? (
                            <span className="text-ink-3">Running</span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-ink-2">
                              <Tick className="h-3.5 w-3.5" /> Done
                            </span>
                          )}
                        </td>
                        <td className="whitespace-nowrap px-5 py-3 tabular-nums text-ink-2">
                          {at ? `${shortDate(at)}, ${timeOf(at)}` : "—"}
                        </td>
                        <td className="max-w-[28rem] truncate px-5 py-3 text-ink-3" title={j.message ?? ""}>
                          {j.message || "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </Card>
          </section>

          <p className="t-meta flex items-start gap-2">
            <Info className="mt-0.5" />
            <span>
              These checks look for broken or missing data: a collector that stopped, a day that did not load, a day
              that is a copy of another, prices that cannot be real. They cannot tell whether an exchange published a
              wrong number.
            </span>
          </p>
        </>
      )}
    </div>
  );
}
