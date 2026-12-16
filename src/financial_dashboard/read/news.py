"""One plain news line per filing: what happened, how big, from whom. Pure.

Exchange headlines are mostly paperwork ("Intimation of Letter of Award", "Press Release"), so the
line is built from facts the pipeline trusts: the event type, BSE's sub-category, the value when it
was trusted enough to be sized, and the company's size. A model summary, when there is one, takes
over the first sentence. BSE's own headline is kept as a second line only when it says something
the line does not.
"""

import re
from html import unescape

from financial_dashboard.extract.rules.counterparty import party_in_headline, short_name

_BOILER = re.compile(
    r"^(?:press release|media release|intimation of letter of award|letter of award|"
    r"announcement under regulation 30.*|disclosure under regulation 30.*|"
    r"outcome of (?:the )?board meeting|board meeting outcome.*|resignation of (?:the )?cfo|"
    r"clarification|credit rating|dividend|financial results?|intimation)\.?$",
    re.I,
)
_INFORMED = re.compile(
    r"^.{0,120}?\bhas informed (?:the )?(?:bse|exchange)\s*(?:regarding|about|that|of)?\s*", re.I
)
_PURSUANT = re.compile(
    r"^(?:pursuant to|in terms of|with reference to)[^,]{0,160}(?:,\s*\d{4})?,\s*", re.I
)
_PLEASE = re.compile(
    r"^(?:please be informed|we wish to inform you|this is to inform you|"
    r"we would like to inform you|kindly note)\s*(?:that\s*)?",
    re.I,
)
_QUARTER = re.compile(
    r"(?:quarter|period|year)(?:\s+and\s+\w+(?:\s+\w+)?)?\s+ended\s+"
    r"(?:(?:on\s+)?\d{1,2}(?:st|nd|rd|th)?\s+)?([A-Za-z]{3,9})\.?,?\s+(\d{4})",
    re.I,
)
_PER_SHARE = re.compile(
    r"(?:rs\.?|₹|inr)\s*([\d]+(?:\.\d+)?)\s*(?:/-)?\s*(?:per|/)\s*(?:equity\s+)?share", re.I
)
# "from X" names the client. "by X" usually names the company's own subsidiary that received the
# order ("receipt of orders by Replus Engitech, a subsidiary"), so it counts only after words that
# make X the one awarding it ("declared L-1 bidder by REC Power Development").
_RATING = (
    ("downgrad", "downgrade"),
    ("upgrad", "upgrade"),
    ("re-affirm", "reaffirm"),
    ("reaffirm", "reaffirm"),
)
_MONTH_NAMES = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
_MONTHS = {m[:3].lower(): m for m in _MONTH_NAMES}


def crore(v: float) -> str:
    """Crore in Indian grouping: 17.14 -> ₹17.1 cr, 3000 -> ₹3,000 cr, 125000 -> ₹1,25,000 cr."""
    if v < 100:
        return f"₹{v:.1f} cr".replace(".0 cr", " cr")
    whole = str(round(v))
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return f"₹{','.join([*groups, tail])} cr"


def size_sentence(ratio: float | None) -> str:
    if ratio is None:
        return ""
    if ratio >= 1:
        return f" That is {ratio:.1f} times the company's whole market value."
    pct = ratio * 100
    if pct < 1:
        return " That is under 1% of the company's market value."
    return f" That is about {pct:.0f}% of the company's market value."


def _quarter(headline: str) -> str:
    m = _QUARTER.search(headline or "")
    if not m:
        return ""
    month = _MONTHS.get(m.group(1)[:3].lower())
    return f" for the quarter ended {month} {m.group(2)}" if month else ""


def rating_in_headline(headline: str) -> str | None:
    low = (headline or "").lower()
    return next((action for word, action in _RATING if word in low), None)


# NSE's line for a press release or a news query carries the title: the one fact worth reading
_TITLED = re.compile(r"\b(?:titled|captioned|captioning)\s*[\"“'‘]?\s*(.+)$", re.I | re.S)
_TITLE_END = re.compile(
    r"[\"”]\s*\.?\s*$|[\"”]\.?\s+(?:The|Copy|Please)\b.*$|\.\s+The response from.*$", re.S
)
# titles that are paperwork: the document's kind, not what happened
# titles that are paperwork: the document's kind, not what happened
# titles that are paperwork: the document's kind, not what happened
_EMPTY_TITLE = re.compile(
    r"^(?:a |the |copy of )?(?:press|media|news) ?release\b(?!.{0,4}[:-]\s*\w+\s+\w+)"
    r"|^(?:investor |corporate )?(?:presentation|announcement|update|intimation|disclosure)s?\W*$"
    r"|^(?:extract|newspaper|pr (?:for|on)|(?:un)?-?audited|financial results?|outcome of)\b"
    r"|^as (?:attached|enclosed)|regulation \d+",
    re.I,
)


def title_in_headline(headline: str) -> str | None:
    """'... a press release dated May 01, 2026, titled "X sells 51,902 units".' -> 'X sells 51,902
    units'. None when the title is paperwork ("Press Release on Financial Results")."""
    m = _TITLED.search(unescape(" ".join((headline or "").split())))
    if not m:
        return None
    title = _TITLE_END.sub("", m.group(1)).strip(" \"“”'‘’.")
    if len(title) < 15 or _EMPTY_TITLE.search(title):
        return None
    return title if len(title) <= 200 else title[:200].rsplit(" ", 1)[0] + " …"


def possessive(name: str) -> str:
    return f"{name}'" if name.endswith("s") else f"{name}'s"


# SEBI's table letters its rows, and the next letter can stick to the name: "Western Railway b)"
_ROW_LETTER = re.compile(r"[\s,;]+\(?[a-z0-9]\s*[).]+\s*$", re.I)


# an order filing can also say one was lost: "Cancellation of Letter of Award received from ..."
_CANCELLED = re.compile(r"\b(?:cancel\w*|terminat\w*|withdraw\w*|rescind\w*|annul\w*)\b", re.I)


def clean_party(cp: str | None) -> str:
    return _ROW_LETTER.sub("", (cp or "").strip()).strip(" ,;.")


def _from(cp: str | None) -> str:
    return f" from {clean_party(cp)}" if clean_party(cp) else ""


def _line(
    et: str, co: str, sub: str, value: float | None, cp: str | None, action: str | None, head: str
) -> str:
    worth = f" worth {crore(value)}" if value else ""
    s = sub.lower()
    if et == "ORDER_WIN":
        if _CANCELLED.search(head):
            return f"An order{_from(cp)} to {co} was cancelled or withdrawn."
        if value:
            return f"{co} won an order{worth}{_from(cp)}."
        return f"{co} won an order{_from(cp)}. No value was found in the filing."
    if et == "ACQUISITION":
        target = f" of {cp.strip()}" if cp and cp.strip() else ""
        return f"{co} announced an acquisition{target}{worth}."
    if et == "FUND_RAISE":
        route = (
            " through a preferential issue of shares"
            if "preferential" in s
            else " through a QIP, selling shares to large investors"
            if "qualified" in s
            else ""
        )
        return f"{co} is raising money{worth}{route}."
    if et == "OPEN_OFFER":
        return f"An open offer or public announcement was filed for {possessive(co)} shares."
    if et == "RESTRUCTURE":
        if "scheme" in s:
            return f"{co} filed an update on a merger or demerger (scheme of arrangement)."
        if "disinvest" in s or "diversif" in s:
            return f"{co} is selling, closing or adding a line of business{worth}."
        return f"{co} announced a restructuring{worth}."
    if et == "AGREEMENT":
        party = f" with {cp.strip()}" if cp and cp.strip() else ""
        return f"{co} signed an agreement or MoU{party}{worth}."
    if et == "CREDIT_RATING":
        by = f" by {cp.strip()}" if cp and cp.strip() else ""
        verb = {"upgrade": "upgraded", "downgrade": "downgraded", "reaffirm": "reaffirmed"}.get(
            (action or "").lower()
        )
        if verb:
            return f"{possessive(co)} credit rating was {verb}{by}."
        return f"{co} received a credit rating update{by}."
    if et == "PRESS_RELEASE":
        title = title_in_headline(head)
        return f"{co} said: “{title}”." if title else f"{co} issued a press release."
    if et == "RESULT":
        return f"{co} published its financial results{_quarter(head)}."
    if et == "BOARD_OUTCOME":
        return f"{co} reported what its board decided at a meeting."
    if et == "KMP_EXIT":
        who = (
            "chief financial officer (CFO)"
            if "financial officer" in s
            else "managing director"
            if "managing director" in s
            else None
        )
        return (
            f"{possessive(co)} {who} resigned." if who else f"A senior executive of {co} resigned."
        )
    if et == "CLARIFICATION":
        title = title_in_headline(head)
        about = f" about the report “{title}”" if title else " about a news report or a price move"
        return f"{co} answered the exchange's question{about}."
    if et == "INSOLVENCY":
        return f"{co} is in insolvency proceedings. This is an update on that process."
    if et == "OPERATIONS":
        return f"{co} reported a disruption or update at its operations."
    if et == "DIVIDEND":
        m = _PER_SHARE.search(head or "")
        amount = f" of ₹{float(m.group(1)):g} per share" if m else ""
        return f"{co} declared or updated a dividend{amount}."
    return f"{co}: {sub}." if sub else f"{co} filed an update."


def filing_words(headline: str, subcategory: str) -> str | None:
    """BSE's headline, trimmed of paperwork, when it says something useful; otherwise None."""
    h = " ".join((headline or "").split())
    h = _PURSUANT.sub("", h)
    h = _INFORMED.sub("", h)
    h = _PLEASE.sub("", h).strip(" .:-")
    if len(h) < 25 or _BOILER.match(h):
        return None
    if h.lower().strip(" .") == (subcategory or "").lower().strip(" ."):
        return None
    h = h[0].upper() + h[1:]
    return h if len(h) <= 220 else h[:220].rsplit(" ", 1)[0] + " …"


def news_line(
    event_type: str | None,
    company: str,
    subcategory: str | None,
    headline: str | None,
    value_cr: float | None,
    ratio: float | None,
    counterparty: str | None = None,
    summary: str | None = None,
    rating_action: str | None = None,
) -> dict:
    """{'line': the plain news sentence, 'detail': BSE's own words or None}.

    `value_cr` should be passed only when it was trusted enough to size the event (a ratio exists);
    an untrusted amount stays out of the sentence.
    """
    co = short_name(company) or "The company"
    sub = subcategory or ""
    if not counterparty and event_type == "ORDER_WIN":
        counterparty = party_in_headline(headline or "", company)
    if not rating_action and event_type == "CREDIT_RATING":
        rating_action = rating_in_headline(headline or "")
    if summary and summary.strip():
        line = summary.strip().rstrip(".") + "."
    else:
        line = _line(
            event_type or "", co, sub, value_cr, counterparty, rating_action, headline or ""
        )
    if ratio is not None and value_cr:
        line += size_sentence(ratio)
    detail = filing_words(headline or "", sub)
    if detail and summary:
        detail = None  # the model has already read the filing; its sentence replaces BSE's
    return {"line": line, "detail": detail}
