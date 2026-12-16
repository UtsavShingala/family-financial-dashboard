"""One company: price, how far from its high, its swing, its accounts, its results days."""

from collections.abc import Iterator

from financial_dashboard.copilot.base import Agent, Company, Line, Link, Question
from financial_dashboard.copilot.say import count, day, pct, price, rs, share, signed_rs
from financial_dashboard.read import portfolio, stock

MOST = 2  # companies answered in one go


def run(q: Question) -> Iterator[Line | Link]:
    if not q.companies:
        yield Line("Which company? Name it or give its ticker, like “How is TCS doing?”")
        yield Link("Search", "/search")
        return
    for c in q.companies[:MOST]:
        yield from _one(c)


def _one(c: Company) -> Iterator[Line | Link]:
    s = stock.stock_page(c.symbol)
    p = s["price"] if s else None
    if not p:
        yield Line(f"**{c.name}** has no prices on record, so there is little to say about it.")
        return
    from_high = (p["close"] / p["range_high"] - 1) * 100 if p["range_high"] else None
    yield Line(
        f"**{c.name}** closed at **{price(p['close'])}** on {day(p['date'])}, "
        f"{pct(p['chg_1d_pct'])} that day, {pct(p['chg_1w_pct'])} over a week and "
        f"{pct(p['chg_1m_pct'])} over a month."
    )
    if from_high is not None:
        yield Line(
            f"Its range over {p['range_sessions']} sessions is {price(p['range_low'])} to "
            f"{price(p['range_high'])}; it is {pct(from_high)} from the top.",
            item=True,
        )
    v = s["volatility"]
    if v:
        yield Line(
            f"A typical day now moves it about {share(v['now_pct'], 1)} (its normal is "
            f"{share(v['long_run_pct'], 1)}); the last one was {v['words']}.",
            item=True,
        )
    f = s["figures"]
    if f and (f["pe"] or f["eps"] is not None):
        bits = []
        if f["pe"]:
            mid = f" (the middle company in its industry: {f['industry_pe']:.0f})"
            bits.append(f"{f['pe']:.0f} times earnings" + (mid if f["industry_pe"] else ""))
        elif f["eps"] is not None and f["eps"] <= 0:
            bits.append("it made a loss over the last four quarters")
        if f["npm"] is not None:
            bits.append(f"it keeps {share(f['npm'])} of its sales as profit")
        if f["roe"] is not None:
            bits.append(f"return on equity {share(f['roe'])}")
        if bits:
            yield Line(f"Accounts: {'; '.join(bits)}.", item=True)
    r = (s["results_days"] or {}).get("summary")
    if r:
        line = (
            f"On its last {count(r['n'], 'results day')} it moved about ±{share(r['typical_pct'], 1)} "
            f"against the market, ahead of it {r['up']} of {r['n']} times."
        )
        if r["range"]:
            line += (
                f" At today's swing, eight in ten fall between {pct(r['range']['low_pct'])} and "
                f"{pct(r['range']['high_pct'])}."
            )
        yield Line(line, item=True)
    if c.held:
        mine = next((x for x in portfolio.portfolio()["positions"] if x["isin"] == c.isin), None)
        if mine and mine["value"] is not None:
            yield Line(
                f"You hold {mine['qty']:g} at an average of {price(mine['avg_price'])}, worth "
                f"{rs(mine['value'])} now: {signed_rs(mine['pnl'])} ({pct(mine['pnl_pct'])}).",
                item=True,
            )
    yield Link(c.symbol, f"/stock/{c.symbol}")


AGENT = Agent(
    intent="stock",
    title="One company",
    examples=("How is TCS doing?", "How does Infosys move on results days?"),
    words=(
        (r"(?:share |stock |current )?price|bhav|cmp|rate|quote|trading at|kitna ka", 1.0),
        (
            r"p ?/ ?e|pe (?:ratio)?|eps|earnings|profit\w*|revenue|margins?|roe|debt|valuation|expensive|mehnga|sasta",
            1.0,
        ),
        (
            r"(?:52|high|low|peak|top) (?:week|from|high|low)|(?:from|near|below|off) (?:its |the )?(?:\d+ week )?(?:high|peak|top|low)",
            1.0,
        ),
        (
            r"results? days?|on results?|after (?:its |the )?(?:last )?results?|swing\w*|volatil\w*|usually move",
            1.0,
        ),
        (r"(?:how|kaisa) (?:is|has|did|chal|ha[iy])", 0.5),
        (r"tell me about|about|details?|baare", 0.4),
        (r"fallen|risen|moved?|performance|perform\w*|chart|history", 0.4),
    ),
    with_company=1.3,
    phrases=(
        "price of infosys",
        "how is tata steel doing",
        "tell me about itc",
        "reliance share price today",
        "what is the pe of hdfc bank",
        "how far is wipro from its 52 week high",
        "market cap of maruti",
        "book value of this company",
        "is tcs more volatile than usual",
        "how does sbi move on results days",
        "what did infosys do after its last results",
        "return on equity of asian paints",
        "how much has zomato fallen from its top",
        "profit of bajaj finance last quarter",
        "debt of vodafone idea",
        "face value of this share",
        "itc ka bhav kya hai",
        "reliance kitne ka hai",
        "paytm kaisa chal raha hai",
        "adani ports ke baare me batao",
        "how has titan done over the last month",
        "dividend yield of coal india",
        "who owns most of this company",
        "promoter holding in suzlon",
        "is hul expensive compared to its peers",
        "eps of larsen",
        "show the chart of irctc",
        "what does this company do",
        "sun pharma 1 year return",
        "how big is nestle",
        "tcs",
        "hdfcbank",
        "infosys results day history",
        "did the share move a lot yesterday",
        "typical daily move of bel",
        "profit margin of dmart",
        "compare its p/e with the industry",
    ),
    run=run,
)
