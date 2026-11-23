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
from financial_dashboard.core.time import IST

CRORE = 1e7


def fetch_list(symbol: str, client: NseClient) -> list[dict]:
    """The company's integrated filings, newest first (one page: 20 rows, which covers the last
    four quarters of financials alongside the governance filings)."""
    payload = client.get_json("financial_results", {"index": "equities", "symbol": symbol})
    rows = payload.get("data") if isinstance(payload, dict) else payload
    return rows if isinstance(rows, list) else []


def fetch_old_list(symbol: str, client: NseClient) -> list[dict]:
    """The company's quarterly results before Integrated Filing, newest first: every quarter
    back to about 2005, each with its broadcast time and, from 2019, an XBRL link."""
    payload = client.get_json(
        "financial_results_old", {"index": "equities", "symbol": symbol, "period": "Quarterly"}
    )
    rows = payload.get("data") if isinstance(payload, dict) else payload
    return rows if isinstance(rows, list) else []


_WHEN_FORMATS = ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M", "%d-%m-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S")


def _when(text: str | None) -> datetime | None:
    """A broadcast time in IST ("09-Jan-2025 21:39:43"), or None when absent or unreadable."""
    t = (text or "").strip().title()
    for fmt in _WHEN_FORMATS:
        for cut in (len(t), 20, 19, 17, 16):  # some answers carry a trailing fraction or zone
            try:
                return datetime.strptime(t[:cut].strip(), fmt).replace(tzinfo=IST)
            except ValueError:
                continue
    return None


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
                "announced": _when(r.get("broadcast_Date")),
            }
        )
    # a revised filing for the same quarter and basis replaces the first: keep the newest one
    out.sort(key=lambda x: (x["period_end"], _stamp(x)), reverse=True)
    seen, unique = set(), []
    for x in out:
        if (x["period_end"], x["basis"]) not in seen:
            seen.add((x["period_end"], x["basis"]))
            unique.append(x)
    return unique


def parse_old_list(rows: list[dict]) -> list[dict]:
    """The old list's quarterly filings in parse_list's shape. Pure. Every quarter is kept, with
    or without an XBRL link (before 2019 there is none), since its date alone is worth having."""
    out = []
    for r in rows:
        if (r.get("cumulative") or "").lower() != "non-cumulative":
            continue
        end = _day(r.get("toDate"))
        if not end:
            continue
        xbrl = (r.get("xbrl") or "").strip()
        announced = _when(r.get("broadCastDate")) or _when(r.get("filingDate"))
        out.append(
            {
                "period_end": end,
                "basis": "consolidated"
                if (r.get("consolidated") or "").lower().startswith("consolidated")
                else "standalone",
                "xbrl": xbrl if xbrl.lower().endswith(".xml") else "",
                "filed": announced.isoformat() if announced else "",
                "announced": announced,
            }
        )
    out.sort(key=lambda x: (x["period_end"], _stamp(x)), reverse=True)
    return out


def _stamp(f: dict) -> float:
    """Sort key for a filing's time: NSE's "09-Jan-2025" text does not sort as a date."""
    return f["announced"].timestamp() if f.get("announced") else 0.0


def first_announced(filings: list[dict]) -> dict[date, datetime]:
    """When each quarter's results first reached the exchange: the earliest filing of that
    quarter on either basis, revisions included. TCS filed its March 2020 standalone results on
    16 Apr 2020 and the consolidated ones on 30 Apr; the market reacted on the 16th. Pure."""
    out: dict[date, datetime] = {}
    for f in filings:
        when = f.get("announced")
        if when is None:
            continue
        end = f["period_end"]
        if end not in out or when < out[end]:
            out[end] = when
    return out


def latest_per_quarter(filings: list[dict]) -> list[dict]:
    """One filing per (quarter, basis) with an XBRL link, the most recent (a revision replaces
    the first), newest quarter first. Pure."""
    best: dict[tuple[date, str], dict] = {}
    for f in filings:
        if not f.get("xbrl"):
            continue
        k = (f["period_end"], f["basis"])
        if k not in best or _stamp(f) > _stamp(best[k]):
            best[k] = f
    return sorted(best.values(), key=lambda f: f["period_end"], reverse=True)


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
