"""Regex extraction of an order value from Indian filing text. First tier; the LLM tier comes later.

Handles: "Rs. 161 crore", "₹2,400 crores", "INR 55.5 Cr", "Rs 12,50,00,000" (plain rupees),
"Rs. 85 lakhs", "USD 12 million" (recorded, not converted). Picks the amount whose surrounding
text mentions an order-related keyword; falls back to the largest amount. Returns that text window
as evidence. Matching runs on the whole text: splitting into sentences first breaks on "Rs.".
"""

import re
from dataclasses import dataclass

_CUR = r"(?P<cur>Rs\.?|INR|₹|Rupees|USD|US\$|\$|EUR|€|GBP|£)"
_NUM = r"(?P<num>\d[\d,]*(?:\.\d+)?)"
_UNIT = r"(?P<unit>crores?|crs?\.?|cr|lakhs?|lacs?|million|mn|mio|billion|bn)?"
_AMOUNT = re.compile(rf"{_CUR}\s*{_NUM}\s*(?:/-)?\s*{_UNIT}\b", re.IGNORECASE)

_KEYWORDS = re.compile(
    r"order|contract|LOA|letter of award|worth|value|valued|aggregat|amounting|"
    r"total consideration|bagged|awarded|received",
    re.IGNORECASE,
)
_WINDOW = 160  # characters of context on each side of a match, used as evidence

# A company's order BOOK (everything it has yet to execute) is a stock; a new order is a flow.
# Filings routinely quote both: "order book increased from ₹2,135 cr to ₹2,433 cr, an addition of
# ₹298 cr". Sizing the event by the book overstates it many times over, so an amount is treated
# as a book figure when the nearest cue before it talks about the book rather than the new order.
_BOOK_CUE = re.compile(
    r"order\s*-?\s*book|orderbook|order backlog|order pipeline|unexecuted orders?|"
    r"outstanding orders?|cumulative orders?|total orders? (?:in hand|book)|orders? in hand|"
    # lowest bidder is not a win: "favourably placed / L1 for orders exceeding ₹12,000 crore"
    r"\bL-?1\b|lowest bidder|favou?rably placed",
    re.IGNORECASE,
)
# A running total says so after the amount: "orders worth ₹13,219 crore so far in the current
# fiscal year (YTD FY27)" (Kalpataru, 24 Sep 2026) is the year's inflow, not this order.
_TOTAL_AFTER = re.compile(
    r"\b(?:so far|till date|to date|year[- ]to[- ]date|YTD|cumulative(?:ly)?)\b", re.IGNORECASE
)
_AFTER_REACH = 40  # characters after the amount in which a running-total cue still counts
_FLOW_CUE = re.compile(
    r"addition of|additional|incremental|fresh orders?|new orders?|worth|valued at|"
    r"value of the (?:said |above |new )?(?:order|contract|work|project)|order value|"
    r"contract value|amounting to|aggregating|total consideration|consideration of|for a sum of",
    re.IGNORECASE,
)
_CUE_REACH = 140  # how far back from the amount a cue still counts

_INR = {"rs", "rs.", "inr", "₹", "rupees"}


@dataclass(frozen=True)
class OrderValue:
    value_cr: float | None  # in ₹ crore when currency is INR, else None
    amount: float  # as written, in the unit written
    unit: str  # crore | lakh | million | billion | plain
    currency: str  # INR | USD | EUR | GBP
    evidence: str  # text window the number came from
    source: str  # headline | pdf


def _currency(token: str) -> str:
    t = token.lower()
    if t in _INR:
        return "INR"
    if t in {"usd", "us$", "$"}:
        return "USD"
    if t in {"eur", "€"}:
        return "EUR"
    return "GBP"


def _unit(token: str | None) -> str:
    t = (token or "").lower().rstrip(".")
    if t.startswith("cr"):
        return "crore"
    if t.startswith(("lakh", "lac")):
        return "lakh"
    if t in {"million", "mn", "mio"}:
        return "million"
    if t in {"billion", "bn"}:
        return "billion"
    return "plain"


def _to_crore(amount: float, unit: str) -> float:
    return {
        "crore": amount,
        "lakh": amount / 100,
        "million": amount / 10,
        "billion": amount * 100,
        "plain": amount / 1e7,
    }[unit]


def _window(text: str, start: int, end: int) -> str:
    """Context around a match, cut on whole words so a quote never starts or ends mid-word."""
    lo, hi = max(0, start - _WINDOW), min(len(text), end + _WINDOW)
    if lo > 0:
        nxt = text.find(" ", lo, start)
        lo = nxt + 1 if nxt != -1 else lo
    if hi < len(text):
        prev = text.rfind(" ", end, hi)
        hi = prev if prev != -1 else hi
    return " ".join(text[lo:hi].split())


def _last(pattern: re.Pattern[str], text: str) -> int:
    pos = -1
    for m in pattern.finditer(text):
        pos = m.end()
    return pos


def is_book_figure(flat: str, start: int, end: int | None = None) -> bool:
    """True when the amount is the order book, a bid not yet won, or a running total - anything
    but the new order: the nearest cue before it says so, or a total cue follows it."""
    if end is not None and _TOTAL_AFTER.search(flat[end : end + _AFTER_REACH]):
        return True
    before = flat[max(0, start - _CUE_REACH) : start]
    book = _last(_BOOK_CUE, before)
    return book != -1 and book > _last(_FLOW_CUE, before)


def _candidates(text: str, source: str) -> list[OrderValue]:
    flat = " ".join(text.split())
    out: list[OrderValue] = []
    for m in _AMOUNT.finditer(flat):
        if is_book_figure(flat, m.start(), m.end()):
            continue
        try:
            amount = float(m.group("num").replace(",", ""))
        except ValueError:
            continue
        if amount <= 0:
            continue
        unit = _unit(m.group("unit"))
        cur = _currency(m.group("cur"))
        # a bare "Rs. 5" with no unit is noise (fees, page numbers): need a unit or 7+ digit rupees
        if unit == "plain" and amount < 1e6:
            continue
        value_cr = _to_crore(amount, unit) if cur == "INR" else None
        out.append(
            OrderValue(value_cr, amount, unit, cur, _window(flat, m.start(), m.end()), source)
        )
    return out


def extract_order_value(headline: str | None, body: str | None) -> OrderValue | None:
    """Best single order value from the headline first, then the PDF text."""
    for text, source in ((headline or "", "headline"), (body or "", "pdf")):
        cands = _candidates(text, source)
        if not cands:
            continue
        keyed = [c for c in cands if _KEYWORDS.search(c.evidence)]
        pool = keyed or cands
        # prefer INR values we can size; among them take the largest (annexures list sub-amounts)
        inr = [c for c in pool if c.value_cr is not None]
        if inr:
            return max(inr, key=lambda c: c.value_cr or 0)
        return max(pool, key=lambda c: c.amount)
    return None
