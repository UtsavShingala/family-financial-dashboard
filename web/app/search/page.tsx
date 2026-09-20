"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { LiquidityBadge } from "@/components/Badges";
import { Empty, ErrorNote, Loading } from "@/components/States";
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
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Search{q && `: “${q}”`}</h1>
      {q.trim().length < 2 && <Empty>Type at least two letters of a company name or symbol above.</Empty>}
      {loading && <Loading what="Searching" />}
      {error && <ErrorNote message={error} />}
      {data && data.results.length === 0 && <Empty>No company matches that.</Empty>}
      {data && data.results.length > 0 && (
        <ul className="divide-y divide-zinc-200 rounded-lg border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-900">
          {data.results.map((r) => (
            <li key={r.isin}>
              <Link
                href={`/stock/${encodeURIComponent(r.symbol ?? r.isin)}`}
                className="flex flex-wrap items-center gap-2 px-4 py-3 hover:bg-zinc-50 dark:hover:bg-zinc-800"
              >
                <span className="font-medium">{r.symbol ?? r.isin}</span>
                <span className="text-sm text-zinc-500">{r.name}</span>
                <LiquidityBadge isSme={r.is_sme} isIlliquid={false} group={r.group} />
                <span className="ml-auto text-sm text-zinc-500">
                  {crore(r.mcap_cr)}
                  {!r.has_prices && " · no price data"}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function SearchPage() {
  // useSearchParams must sit under a Suspense boundary (see Next.js docs: use-search-params)
  return (
    <Suspense fallback={<Loading what="Loading search" />}>
      <Results />
    </Suspense>
  );
}
