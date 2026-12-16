"""How the whole portfolio is doing: worth, profit, what carries it, what needs a look."""

from collections.abc import Iterator

from financial_dashboard.copilot.base import Agent, Line, Link, Question
from financial_dashboard.copilot.say import count, day, names, pct, rs, share, signed_rs
from financial_dashboard.read import portfolio


def run(q: Question) -> Iterator[Line | Link]:
    p = portfolio.portfolio()
    t, held = p["totals"], p["positions"]
    if not held:
        yield Line("No holdings are entered yet. Add them on the Portfolio page.")
        yield Link("Portfolio", "/portfolio")
        return
    up = "profit" if t["pnl"] >= 0 else "loss"
    yield Line(
        f"Your {count(t['positions'], 'holding')} are worth **{rs(t['value'])}**, against "
        f"{rs(t['invested'])} put in: a {up} of **{rs(abs(t['pnl']))}** ({pct(t['pnl_pct'])})."
    )
    priced = [x for x in held if x["value"] is not None]
    last = max((x["price_date"] for x in priced if x["price_date"]), default=None)
    yield Line(
        f"In the last session ({day(last)}) they moved {signed_rs(t['day_change'])}, "
        f"or {pct(t['day_change_pct'], 2)}."
    )
    top = sorted(priced, key=lambda x: -x["value"])[:3]
    part = sum(x["weight_pct"] or 0 for x in top)
    yield Line(
        "Biggest: "
        + names([f"{x['symbol']} ({share(x['weight_pct'])})" for x in top])
        + f". Together that is {share(part)} of the money.",
        item=True,
    )
    by_rs = sorted((x for x in priced if x["pnl"] is not None), key=lambda x: x["pnl"])
    if len(by_rs) >= 2:
        best, worst = by_rs[-1], by_rs[0]
        yield Line(
            f"Adding the most: {best['symbol']}, {signed_rs(best['pnl'])} "
            f"({pct(best['pnl_pct'])}). Costing the most: {worst['symbol']}, "
            f"{signed_rs(worst['pnl'])} ({pct(worst['pnl_pct'])}).",
            item=True,
        )
    look = [x for x in held if x["action"]["code"] == "review"]
    if look:
        look.sort(key=lambda x: -(x["value"] or 0))
        yield Line(
            f"{count(len(look), 'holding has', 'holdings have')} warnings in two or more areas "
            f"(price, accounts, owners): {names([x['symbol'] for x in look])}. These warnings "
            "describe a stock; on the record they did not foretell its price.",
            item=True,
        )
    else:
        yield Line("No holding has warnings in two separate areas.", item=True)
    yield Link("Portfolio", "/portfolio")


AGENT = Agent(
    intent="health",
    title="Your portfolio",
    examples=("How is my portfolio doing?", "Which of my holdings need a look?"),
    words=(
        (r"mera (?:\w+ ){0,2}?(?:portfolio|holdings?|investments?|stocks?|shares?|paisa)", 1.2),
        (r"my (?:\w+ ){0,2}?(?:portfolio|holdings?|investments?|stocks?|shares?|money)", 1.2),
        (r"portfolio|holdings?", 1.0),
        (r"(?:how|kaisa) (?:is|are|am i|chal|ha[iy]n?|doing|perform\w*)", 0.6),
        (r"worth|(?:total|current|net) (?:value|worth|profit|loss)|value of", 1.2),
        (
            r"(?:in|overall|total|net) (?:a )?(?:profit|loss|munafa|nuksan)|munafa|nuksan|p ?& ?l|pnl",
            1.2,
        ),
        (r"(?:biggest|largest|top|sabse bada) (?:\w+ )?(?:holdings?|positions?|investments?)", 1.8),
        (r"(?:best|worst|biggest) (?:\w+ )?(?:performers?|losers?|gainers?|performing)", 0.5),
        (r"(?:my|mera) (?:\w+ ){0,3}?(?:best|worst|losers?|gainers?|winners?)", 1.2),
        (r"warnings?|needs? (?:a )?(?:look|attention)|red flags?|problems?|trouble", 1.2),
        (r"how much (?:have|did|am|has) (?:i|we|my)", 0.8),
        (r"summary|overview|snapshot|status", 0.8),
        (r"(?:up|down|losing|making|red|green)", 0.3),
    ),
    phrases=(
        "how much money do i have in shares right now",
        "what is my total profit",
        "am i in profit or loss overall",
        "give me a summary of my investments",
        "quick status of everything i own",
        "which of my stocks is doing best",
        "which holding has lost me the most",
        "my top five positions",
        "what is the value of my portfolio today",
        "which of my shares have warning signs",
        "anything in my portfolio i need to look at",
        "how many companies do i own",
        "what did my portfolio do yesterday",
        "show my losers",
        "show my winners",
        "which stocks am i losing money on",
        "health check of my holdings",
        "is anything wrong with the shares i own",
        "which of my shares has doubled",
        "what is my smallest holding",
        "how much have i invested in total",
        "mera portfolio kaisa hai",
        "mera total munafa kitna hai",
        "sabse zyada nuksan kis share me hai",
        "mere shares ki value kitni hai",
        "kya mera paisa badha",
        "mere kitne stocks loss me hai",
        "overall kaisa chal raha hai mera",
        "kaunsa share sabse bada hai mera",
        "portfolio overview please",
        "list my holdings by size",
        "how are the things i own doing",
        "net worth in stocks",
        "which stock carries my portfolio",
        "how much did i make today",
        "is my portfolio green or red",
    ),
    run=run,
)
