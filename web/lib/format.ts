// Indian-style numbers and the plain-language labels used across pages.

const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const inr1 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 });

export function crore(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `₹${v >= 100 ? inr.format(v) : inr1.format(v)} cr`;
}

export function pct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined) return "—";
  return `${v > 0 ? "+" : ""}${v.toFixed(digits)}%`;
}

export function ratio(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `${Math.round(v * 100)}%`;
}

export function price(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `₹${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(v)}`;
}

export function shortDate(iso: string): string {
  return new Date(iso.length === 10 ? `${iso}T00:00:00` : iso).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
  });
}

export function timeOf(iso: string): string {
  return iso.slice(11, 16);
}

export function isoDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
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
