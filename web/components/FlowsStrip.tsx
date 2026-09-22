"use client";

import { Card } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { longDate } from "@/lib/format";
import type { FlowsResponse } from "@/lib/types";

// Who was buying the market itself. Foreign and domestic institutions usually pull against each
// other, so both are shown side by side; one day means little, which is why the run of days sits
// beside it.

const CATEGORY: Record<string, { name: string; what: string }> = {
  FII: { name: "Foreign investors", what: "funds investing from outside India" },
  DII: { name: "Indian institutions", what: "mutual funds, insurers and pension money" },
};

function crores(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  const sign = v > 0 ? "+" : v < 0 ? "−" : "";
  return `${sign}₹${Math.abs(v).toLocaleString("en-IN", { maximumFractionDigits: 0 })} cr`;
}

function Side({ code, net, run5, run20 }: { code: string; net: number | null; run5: number | null; run20: number | null }) {
  const c = CATEGORY[code] ?? { name: code, what: "" };
  const tone = net === null ? "" : net > 0 ? "text-up" : net < 0 ? "text-down" : "";
  const runs = [
    run5 !== null && run5 !== undefined ? `5 sessions ${crores(run5)}` : null,
    run20 !== null && run20 !== undefined ? `20 sessions ${crores(run20)}` : null,
  ].filter(Boolean);
  return (
    <div className="min-w-0 p-4 sm:px-5">
      <div className="t-overline">{c.name}</div>
      <div className={`mt-1 text-[1.125rem] font-bold tabular-nums ${tone}`}>{crores(net)}</div>
      <div className="t-meta mt-0.5 leading-snug">
        {net === null ? c.what : `${net > 0 ? "net buyers" : "net sellers"} · ${c.what}`}
      </div>
      {runs.length > 0 && <div className="t-meta mt-1">{runs.join(" · ")}</div>}
    </div>
  );
}

export function FlowsStrip() {
  const { data } = useApi<FlowsResponse>("/flows");
  if (!data?.as_of) return null;
  return (
    <Card className="grid grid-cols-1 divide-y divide-line sm:grid-cols-2 sm:divide-x sm:divide-y-0">
      {["FII", "DII"].map((c) => (
        <Side
          key={c}
          code={c}
          net={data.latest[c]?.net_cr ?? null}
          run5={data.net_5d[c] ?? null}
          run20={data.net_20d[c] ?? null}
        />
      ))}
      <p className="t-meta col-span-full border-t border-line px-4 py-2 sm:px-5">
        Bought minus sold across the whole market on {longDate(data.as_of)}, from NSE.{" "}
        {data.sessions < 5 && "The run of days builds up from here: NSE publishes only the latest day."}
      </p>
    </Card>
  );
}
