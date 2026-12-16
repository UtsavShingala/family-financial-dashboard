"use client";

import { CardSkeletons, Empty, ErrorNote } from "@/components/States";
import { Card, PageHeader, SectionTitle } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { dateYear } from "@/lib/format";
import type { ForecastLab, ForecastRow } from "@/lib/types";

// Whether neural networks forecast better than something simple, tested on days they had not seen.
// A record of an experiment, like the Track record: no number here is a forecast of anything.

const WORD: Record<string, string> = {
  better: "font-semibold text-up",
  worse: "font-semibold text-down",
  "no real difference": "text-ink-2",
  "the yardstick": "t-meta",
};

/** Every series on one row of a table, best score in bold. */
function Scores({
  rows,
  symbols,
  value,
  digits,
  unit = "",
}: {
  rows: ForecastRow[];
  symbols: ForecastLab["params"]["symbols"];
  value: (r: ForecastRow, symbol: string) => number | null | undefined;
  digits: number;
  unit?: string;
}) {
  const best = Object.fromEntries(
    symbols.map(({ symbol }) => [symbol, Math.min(...rows.map((r) => value(r, symbol) ?? Infinity))]),
  );
  return (
    <Card className="overflow-x-auto">
      <table className="w-full min-w-[46rem] text-[0.875rem] tabular-nums">
        <thead className="t-meta text-left">
          <tr className="border-b border-line">
            <th className="px-5 py-2.5 font-semibold">Method</th>
            {symbols.map((s) => (
              <th key={s.symbol} className="px-3 py-2.5 text-right font-semibold" title={s.name}>
                {s.symbol}
              </th>
            ))}
            <th className="px-3 py-2.5 text-right font-semibold">Better on</th>
            <th className="px-5 py-2.5 font-semibold">All together</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((r) => (
            <tr key={r.model}>
              <td className="px-5 py-2.5 font-semibold">{r.label}</td>
              {symbols.map(({ symbol }) => {
                const v = value(r, symbol);
                return (
                  <td key={symbol} className={`px-3 py-2.5 text-right ${v === best[symbol] ? "font-bold text-ink" : "text-ink-2"}`}>
                    {v === null || v === undefined ? "—" : `${v.toFixed(digits)}${unit}`}
                  </td>
                );
              })}
              <td className="px-3 py-2.5 text-right text-ink-2">{r.better_in === undefined ? "—" : `${r.better_in} of ${symbols.length}`}</td>
              <td className={`px-5 py-2.5 ${WORD[r.verdict] ?? ""}`}>
                {r.verdict}
                {r.p !== undefined && <span className="t-meta font-normal"> · p {r.p < 0.001 ? "< 0.001" : r.p.toFixed(3)}</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

const network = (r: ForecastRow) => r.model === "lstm" || r.model === "gru";
const listed = (xs: string[]) => (xs.length < 2 ? (xs[0] ?? "") : `${xs.slice(0, -1).join(", ")} and ${xs.at(-1)}`);

function Verdict({ rows, yardstick, what }: { rows: ForecastRow[]; yardstick: string; what: string }) {
  const nets = rows.filter(network);
  const won = nets.filter((r) => r.verdict === "better");
  const lost = nets.filter((r) => r.verdict === "worse");
  const simple = rows.filter((r) => !network(r) && r.verdict === "better");
  return (
    <p className="text-[0.9375rem] leading-relaxed text-ink-2">
      <strong className="text-ink">
        {won.length === nets.length
          ? `Both networks forecast ${what} better than ${yardstick}.`
          : won.length
            ? `The ${listed(won.map((r) => r.label))} forecast ${what} better than ${yardstick}; the other did not.`
            : lost.length === nets.length
              ? `Both networks did worse than ${yardstick} at ${what}.`
              : `Neither network forecast ${what} better than ${yardstick}.`}
      </strong>
      {simple.length > 0 && ` Better without any network: ${listed(simple.map((r) => r.label))}.`}
    </p>
  );
}

export default function ForecastLabPage() {
  const { data, error, loading } = useApi<ForecastLab | { params: null }>("/research/forecast");
  if (error) return <ErrorNote message={error} />;
  if (loading || !data) return <CardSkeletons count={2} />;
  if (data.params === null) return <Empty title="No run yet">Run `financial-dashboard forecast` to compare the methods.</Empty>;
  const lab = data as ForecastLab;
  const p = lab.params;
  const level = lab.price.find((r) => r.model === "lstm_level");
  const same = lab.price.find((r) => r.model === "same");
  const moving = lab.price.find((r) => r.model === "moving");
  const gold = "GOLDBEES";
  const gain = level && moving ? (1 - level.each[gold].rmse! / moving.each[gold].rmse!) * 100 : null;

  return (
    <div className="space-y-8">
      <PageHeader
        title="Forecast lab"
        subtitle={`Can a neural network say what tomorrow brings better than something simple? Tested on ${p.days.toLocaleString("en-IN")} days from ${dateYear(p.from)} to ${dateYear(p.to)} that no method had seen. A record of an experiment, not a forecast.`}
      />

      <section className="space-y-4">
        <SectionTitle>How big will tomorrow&apos;s move be?</SectionTitle>
        <Verdict rows={lab.volatility} yardstick="GARCH" what="the size of a move" />
        <Scores rows={lab.volatility} symbols={p.symbols} value={(r, s) => r.each[s].miss} digits={3} />
        <p className="t-meta">
          The number is the average miss: how far the expected size of a day&apos;s move was from its real size, in percentage points; lower is
          better. The verdict uses a stricter score (QLIKE), which also punishes being caught by a storm, so the two can disagree.
        </p>
      </section>

      <section className="space-y-4">
        <SectionTitle>What will tomorrow&apos;s price be?</SectionTitle>
        <Verdict rows={lab.price} yardstick="“the same as today”" what="tomorrow's price" />
        <Scores rows={lab.price} symbols={p.symbols} value={(r, s) => r.each[s].rmse} digits={3} unit="%" />
        <p className="t-meta">The number is the typical error (RMSE) of tomorrow&apos;s price, in percent of the price; lower is better.</p>
        <Card className="space-y-3 p-5 text-[0.9375rem] leading-relaxed text-ink-2 sm:p-6">
          <p>
            <strong className="text-ink">Was the direction right?</strong>{" "}
            {lab.price
              .filter(network)
              .map(
                (r) =>
                  `${r.label}: ${p.symbols.map(({ symbol }) => `${symbol} ${Math.round((r.each[symbol].hit ?? 0) * 100)}%`).join(", ")}`,
              )
              .join(". ")}
            . Simply saying “up” every day was right {p.symbols.map(({ symbol }) => `${Math.round(lab.days_up[symbol] * 100)}%`).join(", ")} of
            the time, in the same order.
          </p>
          {level && same && gain !== null && (
            <p>
              <strong className="text-ink">How a forecast can look good and be useless.</strong> The usual tutorial trains on the price itself. On
              gold its typical error was {level.each[gold].rmse!.toFixed(2)}%, against {same.each[gold].rmse!.toFixed(2)}% for saying “same as
              today”
              {gain > 0
                ? `. Set beside a five-day average (${moving!.each[gold].rmse!.toFixed(2)}%) it would still be reported as “${gain.toFixed(0)}% better than the baseline”. The choice of baseline made that claim, not the network.`
                : ". A chart of predicted against actual prices would still look close, because any forecast near yesterday's price does. Only the comparison shows it adds nothing."}
            </p>
          )}
        </Card>
      </section>

      <section className="space-y-4">
        <SectionTitle>How it was tested</SectionTitle>
        <Card className="p-5 text-[0.9375rem] leading-relaxed text-ink-2 sm:p-6">
          <ul className="list-disc space-y-1.5 pl-5">
            <li>
              <strong className="text-ink">Only the past is used.</strong> Each method is fitted on the days before, forecasts the next{" "}
              {p.refit_every} sessions one day at a time, then is fitted again: {p.fits} times. Scaling uses past days only too.
            </li>
            <li>
              <strong className="text-ink">Better has to mean something.</strong> A method counts as better only if its gain over all{" "}
              {p.symbols.length} series together is unlikely to be luck (Diebold-Mariano test, p below {p.alpha}) and it wins on at least four of
              them. That rule was written down before the first run.
            </li>
            <li>
              <strong className="text-ink">The networks are small:</strong> {p.hidden} units that see the last {p.lookback} sessions, the average of{" "}
              {p.seeds} trainings, stopped early on held-out past days. A larger one, or more data, might do better; this does not prove none could.
            </li>
            <li>Series: {p.symbols.map((s) => s.name).join(", ")}.</li>
            {(p.notes ?? []).map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        </Card>
        <p className="t-meta">
          Run on {dateYear(lab.ran_at)} with the code at commit {lab.code_version ?? "—"}.
        </p>
      </section>
    </div>
  );
}
