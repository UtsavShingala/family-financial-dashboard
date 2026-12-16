"""What is coming: results dates, ex-dates and board meetings, with the record of each."""

from collections.abc import Iterator
from datetime import date, timedelta

from financial_dashboard.copilot.base import Agent, Company, Line, Link, Question
from financial_dashboard.copilot.say import count, day, pct, price, rs
from financial_dashboard.core.time import today_ist
from financial_dashboard.read import ahead, stock

SHOWN = 6


def run(q: Question) -> Iterator[Line | Link]:
    if q.companies:
        for c in q.companies[:2]:
            yield from _company(c)
        yield Link("Coming up", "/ahead")
        return
    days, until = _window(q.norm)
    a = ahead.ahead(days=60, mine=True)
    inside = [x for x in a["results"] + a["actions"] if x["date"] <= until.isoformat()]
    inside.sort(key=lambda x: x["date"])
    if not inside:
        coming = sorted(a["results"] + a["actions"], key=lambda x: x["date"])
        yield Line(
            f"Nothing is due for your stocks {days}."
            + (f" The next is {_what(coming[0])}" if coming else "")
        )
    else:
        yield Line(f"{count(len(inside), 'date')} for your stocks {days}:")
    for x in (inside or coming[1 : 1 + SHOWN])[:SHOWN]:
        yield Line(_what(x), item=True)
    if len(inside) > SHOWN:
        yield Line(f"and {len(inside) - SHOWN} more.", item=True)
    yield Link("Coming up", "/ahead")
    yield Link("Calendar", "/results")


def _window(norm: str) -> tuple[str, date]:
    today = today_ist()
    words = set(norm.split())
    if "kal" in words or "tomorrow" in words:
        return "tomorrow", today + timedelta(days=1)
    if "aaj" in words or "today" in words:
        return "today", today
    if "week" in words or "hafte" in words:
        # this week runs to Sunday; "next week" to the one after
        end = today + timedelta(days=6 - today.weekday())
        nxt = "next" in words or "agle" in words
        return ("by the end of next week", end + timedelta(days=7)) if nxt else ("this week", end)
    if "month" in words or "mahine" in words:
        return "in the next 30 days", today + timedelta(days=30)
    return "in the next 60 days", today + timedelta(days=60)


def _what(x: dict) -> str:
    when = day(x["date"], year=False)
    if x["kind"] == "results":
        s = x["summary"]
        size = f" It moves about ±{s['typical_pct']:.1f}% on results days." if s else ""
        est = "expected around" if x["estimated"] else "on"
        return f"**{x['symbol']}** results {est} {when}.{size}"
    if x["kind"] == "dividend" and x["amount"]:
        cash = f", about {rs(x['you_receive_rs'])} for you" if x["you_receive_rs"] else ""
        return (
            f"**{x['symbol']}** dividend of {price(x['amount'])} a share{cash}: ex-date {when}, "
            f"last day to hold it from is {day(x['last_day_to_buy'], year=False)}."
        )
    return f"**{x['symbol']}** {x['subject']}: ex-date {when}."


def _company(c: Company) -> Iterator[Line | Link]:
    s = stock.stock_page(c.symbol) or {}
    own = []
    if c.held:  # worked out for the holdings already, with estimates and the cash due
        a = ahead.ahead(days=60, mine=True)
        own = [x for x in a["results"] + a["actions"] if x["symbol"] == c.symbol]
    for x in sorted(own, key=lambda x: x["date"]):
        yield Line(_what(x))
        if x["kind"] == "results" and x["estimated"]:
            e = x["estimated"]
            yield Line(
                f"The date is not announced yet. In past years it reported that quarter between "
                f"{day(e['earliest'], False)} and {day(e['latest'], False)}.",
                item=True,
            )
    meetings = [m for m in s.get("board_meetings") or [] if m["days_away"] >= 0]
    actions = [x for x in s.get("corporate_actions") or [] if x["upcoming"]]
    if not own:
        for m in meetings:
            what = " ".join((m["purpose"] or "no purpose given").split()).rstrip(".")
            yield Line(f"**{c.symbol}** board meeting on {day(m['meeting_date'])}: {what}.")
        for x in actions:
            yield Line(f"**{c.symbol}** {x['subject']}: ex-date {day(x['ex_date'])}.")
        if not meetings and not actions:
            yield Line(f"Nothing is announced for **{c.name}** yet.")
    past = (s.get("results_days") or {}).get("reactions") or []
    if past:
        last = past[0]
        yield Line(
            f"It last reported on {day(last['announced'])}; the next session it moved "
            f"{pct(last['stock_pct'])}, against {pct(last['market_pct'])} for the market.",
            item=True,
        )


AGENT = Agent(
    intent="ahead",
    title="What is coming up",
    examples=("What is coming up for my stocks?", "When does TCS report results?"),
    words=(
        (
            r"when (?:is|are|will|does|do) .*(?:results?|report\w*|earnings|dividends?|meeting|announce\w*)",
            2.6,
        ),
        (
            r"(?:kab|kal|aaj) .*(?:results?|dividends?|meeting)|(?:results?|dividends?|meeting) .*\bkab|kiske results?",
            2.4,
        ),
        (
            r"(?:upcoming|coming up|coming|due|scheduled|aane wal[aei]|next|agl[aei]) .*(?:results?|dividends?|meetings?|dates?|week|month|days?|events?)",
            2.0,
        ),
        (r"upcoming|coming up|whats (?:coming|next)|calendar|schedule", 1.6),
        (
            r"results? (?:dates?|today|tomorrow|this|next|kab|aaj|kal|season)|results? (?:\w+ )?(?:coming|due|aane|aa rahe)",
            1.8,
        ),
        (r"ex ?dates?|record dates?|last day to (?:buy|hold|get)|eligible", 2.2),
        (r"board meetings?", 1.8),
        (r"(?:tomorrow|next week|this week|next month|agle (?:hafte|mahine))", 0.8),
        (r"report(?:s|ing)? (?:its |their )?(?:results|numbers|earnings|next)", 1.4),
    ),
    phrases=(
        "when does infosys announce results",
        "what is coming up this week for my stocks",
        "any dividends due soon",
        "ex date for itc dividend",
        "whose results are tomorrow",
        "next board meeting of reliance",
        "upcoming events in my portfolio",
        "last day to buy for the dividend",
        "results calendar for january",
        "is any of my companies splitting its shares soon",
        "when is the record date for the bonus",
        "which of my companies have not reported yet",
        "when is the earnings call",
        "kal kis company ka result hai",
        "dividend kab aayega",
        "agle hafte kya kya hai",
        "result kab aayega tcs ka",
        "what date are the quarterly numbers out",
        "who reports next",
        "what should i watch out for next month",
        "is there a rights issue coming",
        "when is the agm",
        "next ex bonus date",
        "how soon are the results",
        "are the numbers out this week or the next",
        "any meeting scheduled",
        "upcoming corporate actions",
        "dates to remember",
        "agle mahine kiske results hai",
        "numbers kis tarikh ko aayenge",
        "what is scheduled for my holdings",
        "when will they declare the dividend",
    ),
    run=run,
)
