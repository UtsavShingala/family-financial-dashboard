// Indian-style numbers and the plain-language labels used across pages.

const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const inr1 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 });
const inr2 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });

export function crore(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `₹${v >= 100 ? inr.format(v) : inr1.format(v)} cr`;
}

export function pct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined) return "—";
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(digits)}%`;
}

export function ratio(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  const p = v * 100;
  return `${p < 10 ? inr1.format(p) : inr.format(p)}%`;
}

export function price(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `₹${inr2.format(v)}`;
}

/** Whole rupees, for holdings: ₹18,396. */
export function rupees(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `₹${inr.format(v)}`;
}

/** A rupee gain or loss with its sign spelled out: +₹604 / −₹604. */
export function signedRupees(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}₹${inr.format(Math.abs(v))}`;
}

function asDate(iso: string): Date {
  return new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);
}

export function shortDate(iso: string): string {
  return asDate(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

/** "29 Dec 2023": a date with its year, for histories longer than a year. */
export function dateYear(iso: string): string {
  return asDate(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function longDate(iso: string): string {
  return asDate(iso).toLocaleDateString("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
}

export function weekday(iso: string): string {
  return asDate(iso).toLocaleDateString("en-IN", { weekday: "short" });
}

export function timeOf(iso: string): string {
  return iso.slice(11, 16);
}

export function isoDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** When the filing landed relative to trading: decides whether speed could have mattered. */
export function sessionLabel(filedAt: string, inMarketHours: boolean): string {
  if (inMarketHours) return "during market hours";
  const day = new Date(`${filedAt.slice(0, 10)}T00:00:00`).getDay();
  if (day === 0 || day === 6) return "on the weekend";
  return timeOf(filedAt) < "09:15" ? "before the market opened" : "after the market closed";
}

export function inDays(n: number): string {
  if (n === 0) return "today";
  if (n === 1) return "tomorrow";
  return `in ${n} days`;
}

/**
 * Evidence is a character window cut from the filing, so it can begin and end mid-word.
 * Drop the partial words and mark the cuts with ellipses.
 */
export function tidyQuote(text: string, max = 260): string {
  let t = text.replace(/\s+/g, " ").trim();
  const startsClean = /^[A-Z0-9₹"“(]/.test(t);
  if (!startsClean) t = t.replace(/^\S*\s+/, "");
  let cut = false;
  if (t.length > max) {
    t = t.slice(0, max).replace(/\s+\S*$/, "");
    cut = true;
  }
  const endsClean = /[.!?)"”]$/.test(t);
  return `${startsClean ? "" : "… "}${t}${cut || !endsClean ? " …" : ""}`;
}

export const EVENT_LABELS: Record<string, string> = {
  ORDER_WIN: "Order win",
  ACQUISITION: "Acquisition",
  FUND_RAISE: "Fund raise",
  OPEN_OFFER: "Open offer",
  RESTRUCTURE: "Restructuring",
  AGREEMENT: "Agreement",
  CREDIT_RATING: "Credit rating",
  PRESS_RELEASE: "Press release",
  RESULT: "Results",
  BOARD_OUTCOME: "Board outcome",
  KMP_EXIT: "Top exec exit",
  CLARIFICATION: "Clarification",
  INSOLVENCY: "Insolvency",
  OPERATIONS: "Operations",
  DIVIDEND: "Dividend",
};

export function eventLabel(t: string): string {
  return EVENT_LABELS[t] ?? t;
}

export const TIER_LABEL: Record<string, string> = {
  EXTREME: "Bigger than the company",
  VERY_HIGH: "Very large",
  HIGH: "Large",
  MEDIUM: "Moderate",
  LOW: "Small",
  UNKNOWN: "Size not known",
  NOT_MATERIAL: "Not a business event",
};

/**
 * Pull the rupee amount out of NSE's wording so it can be emphasised and read the same way every
 * time: "Dividend - Re 0.25 Per Share", "Dividend - Rs 2 Per Sh" -> label "Dividend", "₹0.25 per share".
 */
export function splitAmount(subject: string): { label: string; amount: string | null } {
  const m = subject.match(/^(.*?)\s*[-–]\s*R[se]s?\.?\s*([\d,]+(?:\.\d+)?)\s*(?:\/-)?\s*(?:per\s*(?:equity\s*)?(?:share|sh)\.?)?\s*$/i);
  if (!m) return { label: subject, amount: null };
  const value = Number(m[2].replace(/,/g, ""));
  return { label: m[1].trim() || "Dividend", amount: `₹${value.toLocaleString("en-IN", { maximumFractionDigits: 2 })} per share` };
}
