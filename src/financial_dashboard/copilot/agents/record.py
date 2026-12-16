"""Whether the app's own warning signs ever worked: hit rates next to base rates."""

import re
from collections.abc import Iterator

from financial_dashboard.copilot.base import Agent, Line, Link, Question
from financial_dashboard.copilot.say import count, day, share
from financial_dashboard.read import track_record

_OUTCOME = {
    "trailed": "trailed the Nifty fund by 5 points or more",
    "fell": "fell 15% or more",
    "beat": "beat the Nifty fund by 5 points or more",
}
_ABOUT = (
    (re.compile(r"200|long|average"), "below_long_avg"),
    (re.compile(r"both average|50 day"), "weak_both_avgs"),
    (re.compile(r"high|25%"), "far_from_high"),
    (re.compile(r"behind|lag\w*"), "lags_index"),
)


def run(q: Question) -> Iterator[Line | Link]:
    t = track_record.latest()
    if not t:
        yield Line("The warning signs have not been tested on history yet.")
        yield Link("Track record", "/track-record")
        return
    p, signs = t["params"], t["summary"]
    useful = [v for v in signs.values() if v["verdict"] != "no useful edge"]
    yield Line(
        f"Tested on {count(p['cases'], 'case')} from {day(p['from'])} to {day(p['to'])}: "
        + (
            f"**none of the {len(signs)} price signs had a useful edge**. After one showed, the "
            "stock did about what any stock did."
            if not useful
            else f"**{len(useful)} of {len(signs)} price signs** did better than chance."
        )
    )
    asked = next((key for rx, key in _ABOUT if rx.search(q.norm) and key in signs), None)
    shown = [signs[asked]] if asked else [v for v in signs.values() if v["tone"] == "caution"][:3]
    for v in shown:
        m = v["main"]
        yield Line(
            f"{v['label']}: the stock {_OUTCOME[v['outcome']]} over the next {v['window']} sessions "
            f"{share(m['hit_rate'] * 100)} of the time, against {share(m['base_rate'] * 100)} for "
            f"any stock ({count(m['n_flags'], 'case')}).",
            item=True,
        )
    yield Line(
        "So a warning describes where a stock is, not where it goes. Warnings about the accounts "
        "and the owners have no tested record yet.",
        item=True,
    )
    yield Link("Track record", "/track-record")


AGENT = Agent(
    intent="record",
    title="Do the warnings work?",
    examples=("Do the warning signs actually work?",),
    words=(
        (r"track record|hit rate|success rate|accura\w*|reliab\w*|back ?test\w*", 2.6),
        (r"(?:signs?|signals?|warnings?|rules?|alerts?|flags?|indicators?)", 1.3),
        (
            r"(?:work\w*|right|wrong|correct|true|useful|trust\w*|sahi|galat|bharosa|kaam|proven|tested|worth)",
            1.3,
        ),
        (r"how often|kitna baar", 1.4),
        (r"200 day|moving average", 0.8),
        (r"(?:your|app|this app|dashboard|aapk[aei]|tumhar[aei]) ", 0.6),
    ),
    phrases=(
        "do your warnings work",
        "how accurate are the signals",
        "how often was a warning right",
        "can i trust these flags",
        "has this rule ever made money",
        "track record of the signs",
        "did stocks with warnings actually fall",
        "is below the 200 day average useful",
        "show me the hit rate",
        "were the alerts better than guessing",
        "how were the rules tested",
        "what is the proof behind the warnings",
        "does being near a high mean anything",
        "have you been right before",
        "success rate of your indicators",
        "aapke signals sahi hote hai kya",
        "warning ke baad share sach me girta hai",
        "kitni baar sahi nikla",
        "bharosa karu in signals pe",
        "is there a real link between a warning and a fall",
        "backtest results",
        "how many times did it fail",
        "is this better than chance",
        "which sign is the most reliable",
        "how good are you at this",
        "do the red flags predict anything",
        "were you wrong often",
        "how do i know the app is right",
        "evidence that the rules work",
        "does the app beat a coin toss",
        "are the good signs any good",
    ),
    run=run,
)
