"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Activity, Briefcase, Calendar, Clock, FileText, HomeIcon, LogOut, Logo, MessageCircle, Newspaper, PanelLeft, Search, Shield, TrendingUp } from "@/components/Icons";
import { StatusBanner, StatusFooter, statusWords, useStatus } from "@/components/SiteStatus";
import { ThemeToggle } from "@/components/ThemeToggle";
import { api } from "@/lib/api";
import { NAV_KEY } from "@/lib/theme";

// The app's frame. Wide screens: a navy sidebar on the left that collapses to an icon rail.
// Phones: a slim top bar and a tab bar at the bottom, within thumb reach. The collapsed state is
// a `data-nav="rail"` stamp on <html>, restored before first paint by the boot script, so the
// widths live in CSS (--side-w) and nothing jumps on load.

type IconType = (p: { className?: string }) => React.JSX.Element;

interface Item {
  href: string;
  label: string;
  short: string; // the phone tab bar has room for one short word
  Icon: IconType;
  tab?: boolean;
  railOnly?: boolean; // Search: the full sidebar has a search box instead
}

const GROUPS: { title: string; items: Item[] }[] = [
  {
    title: "",
    items: [
      { href: "/", label: "Home", short: "Home", Icon: HomeIcon, tab: true },
      // sidebar, and the top bar on phones: the tab bar keeps five
      { href: "/ask", label: "Ask", short: "Ask", Icon: MessageCircle },
    ],
  },
  {
    title: "Your money",
    items: [
      { href: "/portfolio", label: "Portfolio", short: "Portfolio", Icon: Briefcase, tab: true },
      { href: "/brief", label: "This week", short: "Week", Icon: Calendar },
    ],
  },
  {
    title: "What is happening",
    items: [
      { href: "/news", label: "News", short: "News", Icon: Newspaper, tab: true },
      { href: "/filings", label: "Filings", short: "Filings", Icon: FileText, tab: true },
      // sidebar only: the phone tab bar keeps five, and a leaderboard is a desk-time page
      { href: "/movers", label: "Movers", short: "Movers", Icon: TrendingUp },
      { href: "/search", label: "Search", short: "Search", Icon: Search, railOnly: true },
    ],
  },
  {
    title: "What is coming",
    items: [
      { href: "/results", label: "Calendar", short: "Calendar", Icon: Calendar, tab: true },
      { href: "/ahead", label: "Coming up", short: "Ahead", Icon: Clock },
    ],
  },
  {
    title: "Risk",
    items: [
      // sidebar only, like Movers: the phone tab bar keeps five
      { href: "/risk", label: "Risk", short: "Risk", Icon: Shield },
    ],
  },
  {
    title: "Trust",
    items: [
      { href: "/track-record", label: "Track record", short: "Record", Icon: Activity },
      { href: "/forecast-lab", label: "Forecast lab", short: "Lab", Icon: TrendingUp },
      // on phones Status lives in the top bar, so the tab bar keeps five everyday pages
      { href: "/status", label: "Status", short: "Status", Icon: Activity },
    ],
  },
];

const isActive = (pathname: string, href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

// --- collapsed or not: the same external-store pattern as the theme toggle
const railListeners = new Set<() => void>();
const readRail = () => document.documentElement.dataset.nav === "rail";
function subscribeRail(cb: () => void) {
  railListeners.add(cb);
  return () => {
    railListeners.delete(cb);
  };
}
function setRail(on: boolean) {
  if (on) document.documentElement.dataset.nav = "rail";
  else delete document.documentElement.dataset.nav;
  try {
    localStorage.setItem(NAV_KEY, on ? "rail" : "full");
  } catch {
    // private mode: the choice lasts for this page view
  }
  railListeners.forEach((l) => l());
}

/** With no FAMILY_PASSWORD the site is open and "Sign out" would do nothing, so it is hidden. */
function useAuthRequired(): boolean {
  const pathname = usePathname();
  const [required, setRequired] = useState(false);
  useEffect(() => {
    let cancelled = false;
    api<{ auth_required: boolean }>("/me")
      .then((me) => {
        if (!cancelled) setRequired(me.auth_required);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [pathname]);
  return required;
}

function useSignOut() {
  const router = useRouter();
  return async () => {
    await api("/logout", { method: "POST" }).catch(() => undefined);
    router.push("/login");
  };
}

const sideBtn =
  "flex h-10 w-full items-center gap-3 rounded-lg px-3 text-[0.9375rem] font-medium text-side-ink-2 transition-colors hover:bg-side-hover hover:text-side-ink rail:justify-center rail:px-0";

function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const rail = useSyncExternalStore(subscribeRail, readRail, () => false);
  const status = useStatus();
  const authRequired = useAuthRequired();
  const signOut = useSignOut();
  const [q, setQ] = useState("");
  const input = useRef<HTMLInputElement>(null);

  // "/" jumps to search from anywhere, the way most data tools behave
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      const typing = el && (el.tagName === "INPUT" || el.tagName === "SELECT" || el.tagName === "TEXTAREA" || el.isContentEditable);
      if (e.key !== "/" || typing) return;
      e.preventDefault();
      if (input.current && input.current.offsetParent !== null) input.current.focus();
      else router.push("/search");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [router]);

  return (
    <aside
      className="fixed inset-y-0 left-0 z-30 hidden w-[var(--side-w)] flex-col bg-side text-side-ink transition-[width] duration-200 lg:flex"
      aria-label="Main"
    >
      <Link href="/" className="flex h-16 shrink-0 items-center gap-3 px-5 rail:justify-center rail:px-0" aria-label="Family Dashboard, home">
        <Logo inverse className="h-8 w-8 shrink-0" />
        <span className="truncate text-base font-bold tracking-tight rail:hidden">Family Dashboard</span>
      </Link>

      <form
        role="search"
        className="relative mx-3 mb-2 rail:hidden"
        onSubmit={(e) => {
          e.preventDefault();
          if (q.trim().length >= 2) {
            router.push(`/search?q=${encodeURIComponent(q.trim())}`);
            input.current?.blur();
          }
        }}
      >
        <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-side-ink-2" />
        <input
          ref={input}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search a company"
          aria-label="Search a company or symbol"
          className="h-10 w-full rounded-lg border border-side-line bg-side-hover pl-9 pr-8 text-sm text-side-ink outline-none transition-colors placeholder:text-side-ink-2 focus:border-side-ink-2"
        />
        <kbd className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 rounded border border-side-line px-1.5 text-[0.625rem] text-side-ink-2">
          /
        </kbd>
      </form>

      <nav className="no-scrollbar flex-1 overflow-y-auto px-3 pb-4">
        {GROUPS.map((g, n) => (
          <div key={g.title}>
            <div className="px-3 pb-1.5 pt-5 text-[0.6875rem] font-semibold uppercase tracking-[0.085em] text-side-ink-2 opacity-75 rail:hidden">
              {g.title}
            </div>
            {n > 0 && <div className="mx-2 my-3 hidden border-t border-side-line rail:block" />}
            <ul className="space-y-1">
              {g.items.map(({ href, label, Icon, railOnly }) => {
                const active = isActive(pathname, href);
                return (
                  <li key={href} className={railOnly ? "hidden rail:block" : undefined}>
                    <Link
                      href={href}
                      aria-current={active ? "page" : undefined}
                      title={rail ? label : undefined}
                      className={`relative flex h-10 items-center gap-3 rounded-lg px-3 text-[0.9375rem] transition-colors rail:justify-center rail:px-0 ${
                        active
                          ? "bg-side-active font-semibold text-side-ink"
                          : "font-medium text-side-ink-2 hover:bg-side-hover hover:text-side-ink"
                      }`}
                    >
                      {active && <span aria-hidden className="absolute inset-y-2 left-0 w-[3px] rounded-full bg-side-ink" />}
                      <Icon className="h-[1.125rem] w-[1.125rem]" />
                      <span className="truncate rail:hidden">{label}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="space-y-1 border-t border-side-line p-3">
        {status && (
          <Link
            href="/status"
            title={rail ? statusWords(status) : undefined}
            className="flex h-10 items-center gap-3 rounded-lg px-3 text-sm text-side-ink-2 transition-colors hover:bg-side-hover hover:text-side-ink rail:justify-center rail:px-0"
          >
            <span
              aria-hidden
              className={`h-2 w-2 shrink-0 rounded-full ${status.status === "ok" ? "bg-side-ok" : "bg-side-warn"}`}
            />
            <span className="truncate rail:hidden">{statusWords(status)}</span>
          </Link>
        )}
        <ThemeToggle className={sideBtn} withLabel />
        {authRequired && (
          <button type="button" onClick={signOut} title="Sign out" aria-label="Sign out" className={sideBtn}>
            <LogOut />
            <span className="truncate rail:hidden">Sign out</span>
          </button>
        )}
        <button
          type="button"
          onClick={() => setRail(!rail)}
          aria-label={rail ? "Expand the sidebar" : "Collapse the sidebar"}
          title={rail ? "Expand the sidebar" : "Collapse the sidebar"}
          className={sideBtn}
        >
          <PanelLeft />
          <span className="truncate rail:hidden">Collapse</span>
        </button>
      </div>
    </aside>
  );
}

function PhoneTopBar() {
  const authRequired = useAuthRequired();
  const signOut = useSignOut();
  const icon = "grid h-10 w-10 place-items-center rounded-lg text-ink-2 transition-colors hover:bg-surface-2 hover:text-ink";
  return (
    <header className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b border-line bg-page/90 px-3.5 backdrop-blur-md lg:hidden">
      <Link href="/" className="flex items-center gap-2.5 font-bold tracking-tight" aria-label="Family Dashboard, home">
        <Logo className="h-8 w-8" />
        <span className="hidden min-[380px]:inline">Family Dashboard</span>
      </Link>
      <div className="ml-auto flex items-center">
        <Link href="/ask" aria-label="Ask a question" className={icon}>
          <MessageCircle className="h-5 w-5" />
        </Link>
        <Link href="/search" aria-label="Search a company" className={icon}>
          <Search className="h-5 w-5" />
        </Link>
        <Link href="/status" aria-label="Status of the data" className={icon}>
          <Activity className="h-5 w-5" />
        </Link>
        <ThemeToggle className={icon} />
        {authRequired && (
          <button type="button" onClick={signOut} aria-label="Sign out" className={icon}>
            <LogOut className="h-5 w-5" />
          </button>
        )}
      </div>
    </header>
  );
}

function PhoneTabBar() {
  const pathname = usePathname();
  const tabs = GROUPS.flatMap((g) => g.items).filter((i) => i.tab);
  return (
    <nav
      aria-label="Main"
      className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-surface/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md lg:hidden"
    >
      <ul className="grid" style={{ gridTemplateColumns: `repeat(${tabs.length}, minmax(0, 1fr))` }}>
        {tabs.map(({ href, short, label, Icon }) => {
          const active = isActive(pathname, href);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-label={label}
                aria-current={active ? "page" : undefined}
                className={`relative flex h-16 flex-col items-center justify-center gap-1 text-[0.6875rem] font-semibold transition-colors ${
                  active ? "text-accent-ink" : "text-ink-3 hover:text-ink"
                }`}
              >
                {active && <span aria-hidden className="absolute inset-x-5 top-0 h-[3px] rounded-b-full bg-accent" />}
                <Icon className="h-[1.375rem] w-[1.375rem]" />
                {short}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  if (pathname === "/login") return <main className="frame flex-1 py-10">{children}</main>;
  return (
    <>
      <Sidebar />
      <PhoneTopBar />
      <div className="flex min-h-dvh flex-1 flex-col pb-[calc(4rem+env(safe-area-inset-bottom))] transition-[padding] duration-200 lg:pb-0 lg:pl-[var(--side-w)]">
        <StatusBanner />
        <main className="frame flex-1 pb-12 pt-6 sm:pt-9">{children}</main>
        <StatusFooter />
      </div>
      <PhoneTabBar />
    </>
  );
}
