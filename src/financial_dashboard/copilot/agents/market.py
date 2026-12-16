"""The whole market: how the Nifty did, the mood, and what moved most."""

from collections.abc import Iterator
from datetime import timedelta

from financial_dashboard.copilot.base import Agent, Line, Link, Question
from financial_dashboard.copilot.say import day, pct, share
from financial_dashboard.db.session import session
from financial_dashboard.read import movers, portfolio, risk

_MOOD = {"calm": "calm", "normal": "normal", "nervous": "nervous", "stormy": "stormy"}
SHOWN = 5


def window_in(norm: str) -> str:
    """The Movers window a question asks about; a day when it does not say."""
    words = set(norm.split())
    if words & {"year", "yearly", "saal", "12"}:
        return "1y"
    if words & {"quarter", "months"}:
        return "3m"
    if words & {"month", "mahine", "monthly"}:
        return "1m"
    if words & {"week", "hafte", "weekly"}:
        return "1w"
    return "1d"


def run(q: Question) -> Iterator[Line | Link]:
    window = window_in(q.norm)
    with session() as s:
        fund = portfolio.benchmark_series(s)
    end = fund.days[-1]
    if window == "1d":
        back, span = fund.values[-2], f"on {day(end)}"
    else:
        back = fund.at(end - timedelta(days=movers.WINDOWS[window][1]))
        span = f"over {movers.WINDOWS[window][0]}, to {day(end)}"
    yield Line(f"The Nifty 50 fund moved **{pct((fund.values[-1] / back - 1) * 100, 2)}** {span}.")
    mood = risk.market_mood()
    if mood:
        yield Line(
            f"Market mood: {_MOOD.get(mood['label'], mood['label'])}. Its daily swings are bigger "
            f"than on {share(mood['percentile'])} of days since 2020, and it is "
            f"{pct(mood['below_high_pct'])} from its high.",
            item=True,
        )
    m = movers.leaders(window)
    for title, rows in (("Up most", m["gainers"]), ("Down most", m["losers"])):
        yield Line(
            f"{title}: " + ", ".join(f"{r['symbol']} {pct(r['pct'])}" for r in rows[:SHOWN]) + ".",
            item=True,
        )
    if m["sectors"]:
        best, worst = m["sectors"][0], m["sectors"][-1]
        yield Line(
            f"Best sector: {best['industry']} ({pct(best['median_pct'])} for its middle stock). "
            f"Worst: {worst['industry']} ({pct(worst['median_pct'])}).",
            item=True,
        )
    yield Link("Movers", "/movers")


AGENT = Agent(
    intent="market",
    title="The market",
    examples=("What moved in the market today?", "How did the Nifty do this week?"),
    words=(
        (r"market|bazaa?r", 1.4),
        (r"nifty(?: 50)?(?! (?:it|bank|auto|pharma|metal|fmcg|realty|energy))|sensex", 1.6),
        (
            r"(?:top|biggest|highest|best|worst|sabse zyada) (?:\w+ )?(?:gainers?|losers?|movers?|rise|fall)",
            2.0,
        ),
        (r"gainers?|losers?|movers?", 1.0),
        (r"mood|sentiment|mahaul|fear|nervous", 1.8),
        (
            r"(?:what|which|kaunsa|kya) (?:\w+ ){0,3}?(?:moved|rallied|jumped|crashed|fell|rose|badhega|girega|went up|went down|bhaag\w*)",
            1.2,
        ),
        (r"fiis?|diis?|foreign (?:investors?|money)|circuit", 1.6),
        (r"(?:my|mera|our) ", -1.0),
        (r"if|agar|suppose", -1.2),
    ),
    phrases=(
        "how did the market do today",
        "top gainers",
        "top losers this week",
        "what is the nifty at",
        "is the market up or down",
        "why is the market falling today",
        "market mood right now",
        "which stocks jumped the most",
        "sensex today",
        "how are small caps doing",
        "did midcaps beat large caps",
        "how many stocks rose and how many fell",
        "was it a broad rally",
        "india vix",
        "did the market open lower",
        "how was friday for stocks",
        "foreign investors buying or selling today",
        "aaj market kaisa raha",
        "nifty kitna gira",
        "sabse zyada kaunsa share badha aaj",
        "bazaar me tezi hai ya mandi",
        "biggest movers this month",
        "what fell the most this year",
        "how did the nifty do this month",
        "upper circuit stocks today",
        "is the market near its high",
        "market overview",
        "how are markets globally",
        "gap up or gap down",
        "which shares crashed today",
        "market ka mahaul kaisa hai",
        "advance decline ratio",
        "trading volume in the market today",
        "how has the index done this week",
    ),
    run=run,
)
