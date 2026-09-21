"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { LiquidityBadge } from "@/components/Badges";
import { CompanyAvatar } from "@/components/CompanyAvatar";
import { ChevronRight, Search } from "@/components/Icons";
import { Empty, ErrorNote, Loading } from "@/components/States";
import { Card, PageHeader, controlClass } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { qs } from "@/lib/api";
import { crore } from "@/lib/format";
import type { SearchResult } from "@/lib/types";

/** The page's own box: phones and the collapsed sidebar have no search field of their own. */
function SearchBox({ initial }: { initial: string }) {
  const router = useRouter();
  const [value, setValue] = useState(initial);
  return (
    <form
      role="search"
      className="relative"
      onSubmit={(e) => {
        e.preventDefault();
        if (value.trim().length >= 2) router.replace(`/search?q=${encodeURIComponent(value.trim())}`);
      }}
    >
      <Search className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-ink-3" />
      <input
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="Company name, NSE or BSE symbol, BSE code or ISIN"
        aria-label="Search a company"
        autoFocus
        enterKeyHint="search"
        className={`${controlClass} h-12 w-full pl-11 text-base`}
      />
    </form>
  );
}

function Results() {
  const q = useSearchParams().get("q") ?? "";
  const { data, error, loading } = useApi<{ q: string; results: SearchResult[] }>(
    q.trim().length >= 2 ? `/search${qs({ q })}` : null,
  );

  return (
    <div className="max-w-4xl space-y-8">
      <PageHeader
        title={q ? <>Results for “{q}”</> : "Search"}
        subtitle="Find a company by name, NSE or BSE symbol, BSE code or ISIN."
      />
      <SearchBox key={q} initial={q} />
      {q.trim().length < 2 && <Empty>Type at least two letters and press Enter.</Empty>}
      {loading && <Loading what="Searching" />}
      {error && <ErrorNote message={error} />}
      {data && data.results.length === 0 && <Empty title="No match">No company matches that.</Empty>}
      {data && data.results.length > 0 && (
        <Card className="divide-y divide-line overflow-hidden">
          {data.results.map((r) => (
            <Link
              key={r.isin}
              href={`/stock/${encodeURIComponent(r.symbol ?? r.isin)}`}
              className="flex items-center gap-4 px-5 py-4 transition-colors hover:bg-surface-2"
            >
              <CompanyAvatar name={r.name} symbol={r.symbol} />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="t-symbol">{r.symbol ?? r.isin}</span>
                  <LiquidityBadge isSme={r.is_sme} isIlliquid={false} group={r.group} />
                </div>
                <div className="t-name mt-0.5 truncate">{r.name}</div>
              </div>
              <div className="text-right">
                <div className="text-base font-bold tabular-nums">{crore(r.mcap_cr)}</div>
                {!r.has_prices && <div className="t-meta">no price data</div>}
              </div>
              <ChevronRight className="h-5 w-5 text-ink-3" />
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
