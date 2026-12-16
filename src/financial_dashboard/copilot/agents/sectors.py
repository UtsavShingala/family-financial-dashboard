"""The portfolio by sector, and how the sectors themselves moved."""

from collections.abc import Iterator

from financial_dashboard.copilot.agents.market import window_in
from financial_dashboard.copilot.base import Agent, Line, Link, Question
from financial_dashboard.copilot.say import count, names, pct, rs, share
from financial_dashboard.copilot.sector_words import ANY, sectors_in
from financial_dashboard.read import movers, sectors

_OVER = {"1d": "in the last session", "1w": "over a week", "1m": "over a month"}
_OVER |= {"3m": "over 3 months", "1y": "over a year"}


def run(q: Question) -> Iterator[Line | Link]:
    window = window_in(q.norm)
    if window == "1d" and not {"today", "aaj", "day"} & set(q.norm.split()):
        window = "1m"  # "how is IT doing" means lately, not yesterday
    over = _OVER[window]
    s = sectors.by_sector(window)
    mine = {x["sector"]: x for x in s["sectors"]}
    market = {x["industry"]: x for x in movers.leaders(window)["sectors"]}
    named = sectors_in(q.norm)
    for name in named[:3]:
        x, m = mine.get(name), market.get(name)
        if x:
            yield Line(
                f"**{name}** is **{share(x['weight_pct'], 1)}** of your money ({rs(x['value'])}) in "
                f"{count(x['count'], 'company', 'companies')}: {names(x['symbols'], 5)}."
            )
        else:
            yield Line(f"You hold nothing in **{name}**.")
        if m:
            part = (
                f"yours moved {pct(x['yours_pct'])} and "
                if x and x["yours_pct"] is not None
                else ""
            )
            yield Line(
                f"{over.capitalize()}, {part}the sector's middle stock {pct(m['median_pct'])} "
                f"({m['up']} of {m['count']} stocks up).",
                item=True,
            )
    if not named:
        top = s["sectors"][:4]
        if top:
            yield Line(
                f"Your biggest sector is **{top[0]['sector']}**, {share(top[0]['weight_pct'])} of the "
                f"money. Then "
                + names([f"{x['sector']} ({share(x['weight_pct'])})" for x in top[1:]])
                + "."
            )
        ranked = list(market.values())
        if ranked:
            yield Line(
                f"Across the market {over}, best: "
                + names([f"{x['industry']} ({pct(x['median_pct'])})" for x in ranked[:3]])
                + "; worst: "
                + names([f"{x['industry']} ({pct(x['median_pct'])})" for x in ranked[:-4:-1]])
                + ".",
                item=True,
            )
        beat = [
            x for x in s["sectors"] if x["yours_pct"] is not None and x["sector_pct"] is not None
        ]
        beat = [x for x in beat if (x["weight_pct"] or 0) >= 2]
        if beat:
            gap = sorted(beat, key=lambda x: x["yours_pct"] - x["sector_pct"])
            yield Line(
                f"Next to their own sector, your {gap[-1]['sector']} did best "
                f"({pct(gap[-1]['yours_pct'])} against {pct(gap[-1]['sector_pct'])}) and your "
                f"{gap[0]['sector']} worst ({pct(gap[0]['yours_pct'])} against "
                f"{pct(gap[0]['sector_pct'])}).",
                item=True,
            )
    yield Link("Portfolio by sector", "/portfolio")


AGENT = Agent(
    intent="sectors",
    title="Sectors",
    examples=("How much of my money is in banks?", "Which sector did best this month?"),
    words=(
        (r"sectors?|industr(?:y|ies)|sectoral", 2.4),
        (rf"(?:in|on|of|mera|my) (?:{ANY})(?: \w+)?(?= |$)", 1.8),
        (
            rf"(?:{ANY}) (?:sector|stocks?|shares?|companies|pack|index|wale|mein|exposure|holdings?)",
            1.8,
        ),
        (r"nifty (?:it|bank|auto|pharma|metal|fmcg|realty|energy)", 2.2),
        (r"exposure|exposed|heaviest|heavy on|overweight|allocation|allocated", 1.6),
        (r"how much .*(?:in|mein) ", 0.6),
    ),
    phrases=(
        "how much do i have in banks",
        "which sector am i heaviest in",
        "it sector performance",
        "which sector did best this month",
        "my exposure to power",
        "how is pharma doing",
        "split of my portfolio by industry",
        "how much of my money is in metals",
        "are auto stocks up",
        "which industries am i missing",
        "is banking beating it this year",
        "nifty bank versus nifty it",
        "how did my bank shares do against the sector",
        "do i own any chemical companies",
        "list my nbfcs",
        "how many fmcg stocks do i have",
        "worst sector this week",
        "which sector is leading",
        "sector wise breakup",
        "am i overweight in financials",
        "it me kitna paisa hai",
        "bank sector kaisa chal raha hai",
        "kaunsa sector sabse accha hai is mahine",
        "cement me kitna lagaya hai",
        "how much have i put in real estate companies",
        "what percent is in government companies",
        "how have chemicals done since june",
        "is telecom rallying",
        "energy stocks this month",
        "do i have any textile shares",
        "my weight in capital goods",
        "are defence shares doing well",
        "which part of the market is weakest by industry",
        "pharma ka performance",
        "sector rotation lately",
    ),
    run=run,
)
