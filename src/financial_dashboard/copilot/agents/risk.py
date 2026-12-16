"""How far it can fall: what-ifs, past falls, spread, and how wide a year can be."""

import re
from collections.abc import Iterator

from financial_dashboard.copilot.base import Agent, Line, Link, Question
from financial_dashboard.copilot.say import day, names, pct, rs, share
from financial_dashboard.copilot.sector_words import ANY, sectors_in
from financial_dashboard.copilot.text import percent_in
from financial_dashboard.read import risk, sectors

_FALLS = (
    r"falls?|crash\w*|drops?|tanks?|sinks?|collapse\w*|girega|corrects?|correction|tut\w*|slump"
)
_WHAT_IF = re.compile(
    rf"\b(?:if|suppose|agar|assume|say|toh)\b.*|\b(?:{_FALLS})\b.*\d|\d.*\b(?:{_FALLS})\b"
)


def run(q: Question) -> Iterator[Line | Link]:
    asked = percent_in(q.norm)
    named = sectors_in(q.norm)
    if named and (asked or _WHAT_IF.search(q.norm)):
        yield from _sector_falls(named[0], asked or 20.0)
        return
    r = risk.risk()
    if r.get("empty"):
        yield Line("Risk needs at least two holdings with prices.")
        yield Link("Portfolio", "/portfolio")
        return
    p, bench = r["portfolio"], r["portfolio"]["bench_drawdown"]
    if asked or re.search(r"\b(?:if|suppose|agar)\b", q.norm):
        fall = asked or 20.0
        hit = p["beta"] * fall
        yield Line(
            f"If the Nifty fell {share(fall)}, your holdings would be down about **{share(hit)}**, "
            f"or **{rs(p['value'] * hit / 100)}** of today's {rs(p['value'])}, if they moved with "
            "it as they have since 2020."
        )
        yield Line(
            f"That comes from a beta of {p['beta']:.2f}: in a week when the Nifty moved 1%, yours "
            f"moved about {p['beta']:.1f}%. It explains {share(p['beta_r2'] * 100)} of your "
            "weekly moves, so a real fall could be smaller or larger.",
            item=True,
        )
    else:
        d = p["drawdown"]
        yield Line(
            f"Your holdings' deepest fall since 2020 was **{pct(d['worst_pct'])}** "
            f"({day(d['peak'])} to {day(d['trough'])}); the Nifty fund's was "
            f"{pct(bench['worst_pct'])}. Today they are {pct(d['current_pct'])} from their high."
        )
    t = r["together"]
    yield Line(
        f"{p['holdings']} holdings move like about **{t['bets']} unrelated stocks**: many rise and "
        "fall on the same days.",
        item=True,
    )
    o = risk.outlook()
    covid = next((x for x in o.get("stress", []) if "covid" in x["name"].lower()), None)
    if covid:
        yield Line(
            f"The COVID crash again would take today's holdings down {share(-covid['mine']['worst_pct'])} "
            f"at the worst ({rs(-covid['mine']['worst_change'])}), against "
            f"{share(-covid['fund']['worst_pct'])} for the Nifty fund.",
            item=True,
        )
    if not o.get("empty"):
        m = o["mine"]
        yield Line(
            f"Reshuffling past days into {o['paths']:,} possible years, 9 in 10 ended between "
            f"{rs(m['end']['p05'])} and {rs(m['end']['p95'])}. That is how wide a year can be, not "
            "a forecast.",
            item=True,
        )
    yield Link("Risk", "/risk")


def _sector_falls(name: str, fall: float) -> Iterator[Line | Link]:
    s = sectors.by_sector("1d")
    row = next((x for x in s["sectors"] if x["sector"] == name), None)
    total = sum(x["value"] for x in s["sectors"])
    if row is None:
        yield Line(f"You hold nothing in {name}, so a fall there would not hit you directly.")
        yield Link("Portfolio by sector", "/portfolio")
        return
    loss = row["value"] * fall / 100
    yield Line(
        f"If your {name} stocks fell {share(fall)}, you would lose about **{rs(loss)}**: that is "
        f"**{share(loss / total * 100, 1)}** of the portfolio, because {name} is "
        f"{share(row['weight_pct'])} of it."
    )
    yield Line(f"Your stocks there: {names(row['symbols'], 6)}.", item=True)
    yield Line(
        "This counts only that sector. Others usually fall with it, so a real one would cost more.",
        item=True,
    )
    yield Link("Portfolio by sector", "/portfolio")
    yield Link("Risk", "/risk")


AGENT = Agent(
    intent="risk",
    title="Risk and what-ifs",
    examples=("What if the market falls 20%?", "How risky is my portfolio?"),
    words=(
        (r"risk\w*|khatra|safe|safety|volatil\w*|beta", 1.8),
        (rf"(?:if|suppose|agar|assume|what happens) .*(?:{_FALLS}|\d+%)", 2.4),
        (rf"(?:{_FALLS}) .*\d+%|\d+% .*(?:{_FALLS})", 1.4),
        (rf"(?:{ANY}) .*(?:{_FALLS}).*\d|\d+% .*(?:{_FALLS}).*(?:{ANY})", 0.8),
        (r"worst (?:case|fall|drop|year|crash|loss|drawdown)|drawdowns?|deepest fall", 2.0),
        (r"covid|2008|2020 (?:crash|like)|stress|crash (?:like|jaisa)|lockdown", 2.0),
        (r"diversif\w*|spread out|concentrat\w*|all (?:my )?eggs|correlat\w*", 2.2),
        (
            r"(?:move|fall|girega|chal\w*) (?:\w+ )?(?:together|ek saath|same (?:time|day|direction))|ek saath",
            2.0,
        ),
        (
            r"how (?:much|far|bad\w*) (?:\w+ ){0,3}?(?:lose|fall|drop|go down)|(?:could|can|would) (?:i|my|it) (?:\w+ )?(?:lose|fall|drop)",
            1.8,
        ),
        (r"market (?:crash\w*|falls?|girega)|crash\w*", 0.8),
    ),
    phrases=(
        "what happens to my money if the nifty crashes",
        "how much could i lose in a bad year",
        "is my portfolio too risky",
        "how diversified am i",
        "are all my eggs in one basket",
        "do my shares move together",
        "what is my beta",
        "worst fall my holdings ever had",
        "how would i have done in the covid crash",
        "stress test my portfolio",
        "what if bank stocks fall 30%",
        "suppose the market drops 15% tomorrow",
        "how volatile are my investments",
        "how long did it take to recover from the last crash",
        "am i taking more risk than the index",
        "standard deviation of my returns",
        "which of my stocks behave the same",
        "how far am i below my peak",
        "chance of a big loss next year",
        "what would a recession do to my portfolio",
        "what if oil prices jump",
        "if the rupee falls how badly am i hit",
        "how bumpy is my portfolio",
        "drawdown of my holdings",
        "maximum loss in one day",
        "worst case for next year",
        "is my money concentrated in a few shares",
        "market girega to mera kitna nuksan hoga",
        "kitna risk hai mere portfolio me",
        "sab share ek saath girte hai kya",
        "2008 jaisa crash aaya to",
        "it 20% gir jaye to mujhe kitna nuksan",
        "kya mera paisa surakshit hai",
        "how would these holdings have survived a past crisis",
        "what portion of the swings comes from one stock",
        "how correlated are my holdings",
        "value at risk",
        "how deep can it go",
        "sabse bura kya ho sakta hai",
    ),
    run=run,
)
