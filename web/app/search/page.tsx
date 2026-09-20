"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { LiquidityBadge } from "@/components/Badges";
import { ChevronRight } from "@/components/Icons";
import { Empty, ErrorNote, Loading } from "@/components/States";
import { Card, PageHeader } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { crore } from "@/lib/format";
import type { SearchResult } from "@/lib/types";

function Results() {
  const q = useSearchParams().get("q") ?? "";
  const { data, error, loading } = useApi<{ q: string; results: SearchResult[] }>(
    q.trim().length >= 2 ? `/search${qs({ q })}` : null,
  );

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        title={q ? <>Results for “{q}”</> : "Search"}
        subtitle="Find a company by name, NSE or BSE symbol, BSE code or ISIN."
      />
      {q.trim().length < 2 && <Empty>Type at least two letters in the search box above.</Empty>}
      {loading && <Loading what="Searching" />}
      {error && <ErrorNote message={error} />}
      {data && data.results.length === 0 && <Empty title="No match">No company matches that.</Empty>}
      {data && data.results.length > 0 && (
        <Card className="divide-y divide-line overflow-hidden">
          {data.results.map((r) => (
            <Link
              key={r.isin}
              href={`/stock/${encodeURIComponent(r.symbol ?? r.isin)}`}
              className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-surface-2"
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold">{r.symbol ?? r.isin}</span>
                  <LiquidityBadge isSme={r.is_sme} isIlliquid={false} group={r.group} />
                </div>
                <div className="truncate text-sm text-ink-2">{r.name}</div>
              </div>
              <div className="text-right text-sm">
                <div className="font-medium tabular-nums">{crore(r.mcap_cr)}</div>
                {!r.has_prices && <div className="text-xs text-ink-3">no price data</div>}
              </div>
              <ChevronRight className="h-4 w-4 text-ink-3" />
            </Link>
          ))}
        </Card>
      )}
    </div>
  );
}

export default function SearchPage() {
  // useSearchParams must sit under a Suspense boundary (Next.js docs: use-search-params)
  return (
    <Suspense fallback={<Loading what="Loading search" />}>
      <Results />
    </Suspense>
  );
}
