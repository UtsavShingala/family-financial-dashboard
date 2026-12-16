"""Cash and returns: dividends, profit from sales, XIRR, and the portfolio against the Nifty."""

from collections.abc import Iterator

from financial_dashboard.copilot.base import Agent, Line, Link, Question
from financial_dashboard.copilot.say import count, day, names, pct, price, rs, signed_rs
from financial_dashboard.core.time import today_ist
from financial_dashboard.read import portfolio

_LABEL = {
    "1w": "a week",
    "1m": "a month",
    "3m": "3 months",
    "6m": "6 months",
    "1y": "a year",
    "3y": "3 years",
    "5y": "5 years",
}
_PERIOD = (
    ("5y", ("5 year", "five year", "5 saal", "paanch saal")),
    ("3y", ("3 year", "three year", "3 saal", "teen saal")),
    ("6m", ("6 month", "six month", "half year", "6 mahine")),
    ("3m", ("3 month", "three month", "quarter", "3 mahine")),
    ("1y", ("year", "saal")),
    ("1m", ("month", "mahine")),
    ("1w", ("week", "hafte")),
)


def run(q: Question) -> Iterator[Line | Link]:
    p = portfolio.portfolio()
    words = q.norm
    if any(w in words for w in ("dividend", "divident", "labhansh")):
        yield from _dividends(q, p)
    elif any(w in words for w in ("sold", "sale", "sales", "realis", "realiz", "booked")):
        yield from _sales(p)
    elif any(w in words for w in ("buy date", "purchase date", "bought", "kharidna")):
        yield from _dates(q, p)
    else:
        yield from _returns(words, p)
    yield Link("Portfolio", "/portfolio")


def _dividends(q: Question, p: dict) -> Iterator[Line | Link]:
    rows, t = p["dividends"], p["totals"]
    which = {c.symbol for c in q.companies}
    of = ""
    if which:
        rows = [d for d in rows if d["symbol"] in which]
        of = f" from {names(sorted(which))}"
    since = day(p["dividends_since"])
    year = today_ist().year
    if any(w in q.norm for w in ("this year", "is saal", str(year))):
        rows, since = [d for d in rows if d["ex_date"][:4] == str(year)], f"1 Jan {year}"
    elif any(w in q.norm for w in ("last year", "pichle saal", str(year - 1))):
        rows = [d for d in rows if d["ex_date"][:4] == str(year - 1)]
        since = f"all of {year - 1}"
    total = sum(d["amount"] for d in rows)
    if not rows:
        yield Line(
            f"No dividends{of} on record for {since if 'all' in since else 'since ' + since}."
        )
        return
    span = f"in {since}" if since.startswith("all") else f"since {since}"
    yield Line(f"Dividends{of} {span}: **{rs(total)}** from {count(len(rows), 'payout')}.")
    if t["undated_purchases"]:
        yield Line(
            f"That assumes you already held the shares: {count(t['undated_purchases'], 'purchase')} "
            "have no buy date. Adding dates makes it exact.",
            item=True,
        )
    by: dict[str, float] = {}
    for d in rows:
        by[d["symbol"]] = by.get(d["symbol"], 0) + d["amount"]
    if len(by) > 1:
        top = sorted(by.items(), key=lambda x: -x[1])[:3]
        yield Line("Most from " + names([f"{s} ({rs(v)})" for s, v in top]) + ".", item=True)
    last = rows[0]
    yield Line(
        f"The latest: {last['symbol']}, {price(last['per_share'])} a share, ex-date "
        f"{day(last['ex_date'])}.",
        item=True,
    )


def _sales(p: dict) -> Iterator[Line | Link]:
    t = p["totals"]
    if not t["sales_count"]:
        yield Line(
            "No sales are recorded, so there is no realised profit yet. A sale is added under a "
            "holding's Details on the Portfolio page."
        )
        return
    yield Line(
        f"You have realised **{signed_rs(t['realised_pnl'])}** from "
        f"{count(t['sales_count'], 'sale')}, matching the oldest purchases first."
    )


def _dates(q: Question, p: dict) -> Iterator[Line | Link]:
    which = {c.isin for c in q.companies}
    for x in (x for x in p["positions"] if x["isin"] in which):
        dated = [lot for lot in x["lots"] if lot["buy_date"]]
        when = names([day(lot["buy_date"]) for lot in dated]) if dated else "no date entered"
        yield Line(
            f"**{x['symbol']}**: {x['qty']:g} shares at an average of {price(x['avg_price'])}; "
            f"bought: {when}."
        )
    missing = p["totals"]["undated_purchases"]
    if missing:
        yield Line(
            f"{count(missing, 'purchase has', 'purchases have')} no buy date yet. “Add buy dates” "
            "on the Portfolio page takes them all at once.",
            item=bool(which),
        )
    elif not which:
        yield Line("Every purchase has a buy date.")


def _returns(norm: str, p: dict) -> Iterator[Line | Link]:
    t = p["totals"]
    if t["xirr_pct"] is not None:
        yield Line(f"Your yearly return (XIRR), dividends included: **{pct(t['xirr_pct'])}**.")
    perf = portfolio.performance()
    by = {x["key"]: x for x in perf["periods"]}
    asked = next((k for k, ws in _PERIOD if any(w in norm for w in ws) and k in by), None)
    keys = [asked] if asked else [k for k in ("1m", "1y", "3y", "5y") if k in by]
    for k in keys:
        x = by[k]
        if x["pct"] is None or x["benchmark_pct"] is None:
            continue
        gap = x["pct"] - x["benchmark_pct"]
        text = (
            f"Over {_LABEL[k]}, today's holdings moved **{pct(x['pct'])}** and the Nifty fund "
            f"{pct(x['benchmark_pct'])}: {abs(gap):.1f} points {'ahead' if gap >= 0 else 'behind'}."
        )
        if x["lots_covered"] < x["lots_total"]:
            text += (
                f" ({x['lots_covered']} of {x['lots_total']} purchases have prices that far back.)"
            )
        yield Line(text, item=k != asked)
    if t["xirr_pct"] is None:
        yield Line(
            f"This follows what you hold today backwards. Your real return (XIRR) needs buy dates: "
            f"{t['xirr_missing']}.",
            item=True,
        )


AGENT = Agent(
    intent="money",
    title="Dividends and returns",
    examples=("How much did I get in dividends this year?", "Am I beating the Nifty?"),
    words=(
        (
            r"dividends? (?:\w+ ){0,4}?(?:got|get|received?|earn\w*|income|mila|aaya|this year|last year|total|so far)",
            2.2,
        ),
        (
            r"(?:how much|kitna|total) (?:\w+ ){0,4}?dividends?|(?:got|received?|earn\w*) .*dividends?",
            2.4,
        ),
        (r"dividends?", 0.9),
        (r"xirr|cagr|yearly return|annual(?:ised|ized)? return|returns?", 2.2),
        (r"reali[sz]ed|booked|from (?:my )?sales?|sold|i (?:\w+ )?sell|becha", 1.8),
        (
            r"(?:beat\w*|vs|versus|against|compared? (?:to|with)|better than|ahead of|behind|outperform\w*|se (?:zyada|behtar|accha)) (?:\w+ ){0,2}?(?:nifty|index|market|sensex|benchmark)",
            2.6,
        ),
        (r"(?:buy|purchase) dates?|when did i (?:buy|purchase|kharidna)|bought|kab kharidna", 2.2),
        (r"(?:my|mera|i|we) ", 0.4),
        (r"(?:capital )?gains?", 0.6),
    ),
    phrases=(
        "how much dividend did i get this year",
        "total dividends received",
        "what is my xirr",
        "my yearly return",
        "am i beating the nifty",
        "how do i compare with the index over three years",
        "profit from shares i sold",
        "how much have i booked",
        "which sale made the most profit",
        "when did i buy titan",
        "how long have i held itc",
        "list my sales",
        "what did i pay for infosys",
        "dividends from itc so far",
        "my return since i started",
        "by how much am i behind the benchmark",
        "what is my dividend yield on cost",
        "what was my first purchase",
        "dividend se kitna paisa aaya",
        "nifty se zyada kamaya kya maine",
        "pichle saal kitna return mila",
        "maine kab kharida tha",
        "realised gains this year",
        "cash received from my holdings",
        "return on my money over five years",
        "annualised return",
        "did i do better than an index fund",
        "which company paid me the most dividend",
        "how much did i earn from selling",
        "date of my last purchase",
        "my performance over six months",
        "how much money came in as dividends",
        "mera return kitna hai",
        "how many percentage points ahead of the market am i",
        "capital gains booked so far",
        "share bechke kitna kamaya",
    ),
    run=run,
)
