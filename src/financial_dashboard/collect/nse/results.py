"""Quarterly results from NSE: the list of filings per company, and the figures in each XBRL.

`integrated-filing-results` lists a company's filings since SEBI's "Integrated Filing" (2025), each
with an XBRL link; the older `corporates-financial-results` list stops in January 2025.
The XBRL holds the quarter's numbers under standard Ind-AS tags, in rupees, for the context
"OneD" (the quarter itself). Profit, revenue and EPS are read; equity is not in quarterly filings,
so ROE cannot come from here.
"""

import re
from datetime import date, datetime

from financial_dashboard.collect.nse.client import NseClient

CRORE = 1e7


def fetch_list(symbol: str, client: NseClient) -> list[dict]:
    """The company's integrated filings, newest first (one page: 20 rows, which covers the last
    four quarters of financials alongside the governance filings)."""
    payload = client.get_json("financial_results", {"index": "equities", "symbol": symbol})
    rows = payload.get("data") if isinstance(payload, dict) else payload
    return rows if isinstance(rows, list) else []


def _day(text: str | None) -> date | None:
    t = (text or "").strip()[:11]
    for fmt in ("%d-%b-%Y",):
        try:
            return datetime.strptime(t.title(), fmt).date()
        except ValueError:
            continue
    return None


def parse_list(rows: list[dict]) -> list[dict]:
    """Quarterly financial filings with an XBRL link, newest first. Integrated filings come as
    'Integrated Filing- Financials' (wanted) and '- Governance' (not); the quarter is qe_Date."""
    out = []
    for r in rows:
        if "financ" not in (r.get("type") or "").lower():
            continue
        end, xbrl = _day(r.get("qe_Date")), (r.get("xbrl") or "").strip()
        if not end or not xbrl.lower().endswith(".xml"):
            continue
        out.append(
            {
                "period_end": end,
                "basis": "consolidated"
                if (r.get("consolidated") or "").lower().startswith("consolidated")
                else "standalone",
                "xbrl": xbrl,
                "filed": (r.get("broadcast_Date") or "")[:20],
            }
        )
    # a revised filing for the same quarter and basis replaces the first: keep the newest one
    out.sort(key=lambda x: (x["period_end"], x["filed"]), reverse=True)
    seen, unique = set(), []
    for x in out:
        if (x["period_end"], x["basis"]) not in seen:
            seen.add((x["period_end"], x["basis"]))
            unique.append(x)
    return unique


_FACT = re.compile(
    r"<[\w-]+:(?P<name>[A-Za-z]+)\b(?P<attrs>[^>]*?)>(?P<value>[^<]{1,60})</[\w-]+:(?P=name)>"
)
_EPS_TAGS = (
    "BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations",
    "BasicEarningsLossPerShareFromContinuingOperations",
    "BasicEarningsPerShareAfterExtraordinaryItems",
)


def parse_xbrl(text: str) -> dict:
    """{period_end, basis, eps, profit_cr, revenue_cr} for the quarter (context 'OneD')."""
    facts: dict[str, str] = {}
    for m in _FACT.finditer(text or ""):
        ctx = re.search(r'contextRef="([^"]+)"', m.group("attrs"))
        if ctx and ctx.group(1) == "OneD":
            facts.setdefault(m.group("name"), m.group("value").strip())

    def num(name: str) -> float | None:
        try:
            return float(facts[name])
        except (KeyError, ValueError):
            return None

    end = facts.get("DateOfEndOfReportingPeriod")
    profit = num("ProfitLossForPeriodAttributableToOwnersOfParent")
    if profit is None:
        profit = num("ProfitLossForPeriod")
    revenue = num("RevenueFromOperations")
    eps = next((num(t) for t in _EPS_TAGS if num(t) is not None), None)
    nature = (facts.get("NatureOfReportStandaloneConsolidated") or "").lower()
    return {
        "period_end": date.fromisoformat(end) if end else None,
        "basis": "consolidated" if nature.startswith("consolidated") else "standalone",
        "eps": eps,
        "profit_cr": round(profit / CRORE, 2) if profit is not None else None,
        "revenue_cr": round(revenue / CRORE, 2) if revenue is not None else None,
    }


def trailing(quarters: list[dict]) -> dict | None:
    """Twelve-month figures from the four most recent quarters of one basis, or None when four
    consecutive quarters are not on record (a gap would understate the year)."""
    qs = sorted(quarters, key=lambda q: q["period_end"], reverse=True)[:4]
    if len(qs) < 4 or any(q.get("eps") is None for q in qs):
        return None
    span = (qs[0]["period_end"] - qs[3]["period_end"]).days
    if not 250 <= span <= 300:  # four consecutive quarter ends are about 275 days apart
        return None
    profit = [q.get("profit_cr") for q in qs]
    revenue = [q.get("revenue_cr") for q in qs]
    return {
        "eps": round(sum(q["eps"] for q in qs), 2),
        "profit_cr": round(sum(profit), 2) if None not in profit else None,
        "revenue_cr": round(sum(revenue), 2) if None not in revenue else None,
        "latest": qs[0]["period_end"],
    }
