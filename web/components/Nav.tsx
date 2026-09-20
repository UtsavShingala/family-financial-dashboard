"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { LogOut, Logo, Search } from "@/components/Icons";
import { ThemeToggle } from "@/components/ThemeToggle";
import { api } from "@/lib/api";

const LINKS = [
  { href: "/", label: "Today" },
  { href: "/week", label: "Worth a look" },
  { href: "/results", label: "Calendar" },
  { href: "/portfolio", label: "Portfolio" },
];

export function Nav() {
  const pathname = usePathname();
  const router = useRouter();
  const [q, setQ] = useState("");
  const [authRequired, setAuthRequired] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  // With no FAMILY_PASSWORD on the server the site is open, and "Sign out" would do nothing:
  // only offer it when there is actually a session to end.
  useEffect(() => {
    let cancelled = false;
    api<{ auth_required: boolean }>("/me")
      .then((me) => {
        if (!cancelled) setAuthRequired(me.auth_required);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [pathname]);

  // "/" focuses search from anywhere, the way most data tools behave
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      const typing = el && (el.tagName === "INPUT" || el.tagName === "SELECT" || el.isContentEditable);
      if (e.key === "/" && !typing) {
        e.preventDefault();
        input.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  if (pathname === "/login") return null;

  return (
    <header className="sticky top-0 z-20 border-b border-line bg-page/90 backdrop-blur-md">
      {/* Row 1: brand, search, actions. Row 2 on phones: the tabs, full width and scrollable. */}
      <div className="frame flex flex-wrap items-center gap-x-3 sm:gap-x-8">
        <Link href="/" className="flex shrink-0 items-center gap-2.5 py-2.5 text-[1.0625rem] font-bold tracking-tight" aria-label="Family Dashboard, home">
          <Logo className="h-8 w-8" />
          <span className="hidden min-[420px]:inline">Family Dashboard</span>
        </Link>

        <nav
          className="no-scrollbar order-last -mx-3.5 flex w-[calc(100%+1.75rem)] gap-1 overflow-x-auto border-t border-line px-3.5 text-[0.9375rem] sm:order-none sm:mx-0 sm:w-auto sm:border-t-0 sm:px-0"
          aria-label="Main"
        >
          {LINKS.map((l) => {
            const active = l.href === "/" ? pathname === "/" : pathname.startsWith(l.href);
            return (
              <Link
                key={l.href}
                href={l.href}
                aria-current={active ? "page" : undefined}
                className={`-mb-px shrink-0 whitespace-nowrap border-b-2 px-3 py-3 transition-colors sm:py-4 ${
                  active
                    ? "border-accent font-semibold text-ink"
                    : "border-transparent font-medium text-ink-3 hover:text-ink"
                }`}
              >
                {l.label}
              </Link>
            );
          })}
        </nav>

        <div className="ml-auto flex min-w-0 flex-1 items-center justify-end gap-0.5 sm:flex-none">
          <form
            role="search"
            className="relative min-w-0 flex-1 sm:flex-none"
            onSubmit={(e) => {
              e.preventDefault();
              if (q.trim().length >= 2) {
                router.push(`/search?q=${encodeURIComponent(q.trim())}`);
                input.current?.blur();
              }
            }}
          >
            <Search className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-3" />
            <input
              ref={input}
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search a company"
              aria-label="Search a company or symbol"
              enterKeyHint="search"
              className="h-9 w-full rounded-lg border border-line bg-surface pl-8 pr-3 text-sm outline-none transition-colors placeholder:text-ink-3 focus:border-accent sm:w-64 sm:pr-8"
            />
            <kbd className="pointer-events-none absolute right-2 top-1/2 hidden -translate-y-1/2 rounded border border-line px-1.5 text-[0.625rem] text-ink-3 sm:block">
              /
            </kbd>
          </form>
          <ThemeToggle />
          {authRequired && (
            <button
              type="button"
              onClick={async () => {
                await api("/logout", { method: "POST" }).catch(() => undefined);
                router.push("/login");
              }}
              aria-label="Sign out"
              title="Sign out"
              className="grid h-9 w-9 shrink-0 place-items-center rounded-lg text-ink-3 transition-colors hover:bg-surface-2 hover:text-ink"
            >
              <LogOut />
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
