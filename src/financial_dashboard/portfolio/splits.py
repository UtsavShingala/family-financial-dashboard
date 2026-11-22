"""Splits and bonuses after a purchase, read from the price files themselves. Pure.

On the ex-date of a split or bonus NSE adjusts PREV_CLOSE: after a 1:10 split the day's previous
close is a tenth of the close stored the day before. So the ratio yesterday's close / today's
PREV_CLOSE is the number of new shares per old one. When the file failed to adjust, the jump in
the close itself is read the same way (performance.adjusted_prev). Only clean ratios count:
smaller adjustments are dividends or rights issues, which do not change how many shares are held.

Nothing is changed automatically. The page shows the split and offers to adjust a purchase,
because only the person who typed it knows whether they entered the shares bought then or held now.
"""

import re
from dataclasses import dataclass
from datetime import date

from financial_dashboard.portfolio.performance import NICE_RATIOS, Bar, adjusted_prev

MIN_SHARE_EVENT = 1.2  # below this an adjustment is a dividend or a rights issue, not new shares
SNAP_TOLERANCE = 0.03


@dataclass(frozen=True)
class ShareEvent:
    day: date
    factor: float  # new shares per old share: 10 for a 1:10 split, 2 for a 1:1 bonus, 0.1 back


def _snap(r: float) -> float | None:
    """Snap to a clean ratio (1.5, 2, 2.5 ... 100, or one over them), or None."""
    for nice in (*NICE_RATIOS, *(1 / x for x in NICE_RATIOS)):
        if abs(r / nice - 1) <= SNAP_TOLERANCE:
            return nice
    return None


def share_events(bars: list[Bar]) -> list[ShareEvent]:
    """Days on which the number of shares changed, from consecutive bars sorted by day."""
    bars = sorted((b for b in bars if b.close), key=lambda b: b.day)
    out = []
    for prev, cur in zip(bars, bars[1:], strict=False):
        adj = adjusted_prev(cur.prev_close or prev.close, cur.close)
        if not adj:
            continue
        ratio = prev.close / adj
        if ratio >= MIN_SHARE_EVENT or ratio <= 1 / MIN_SHARE_EVENT:
            nice = _snap(ratio)
            if nice is not None:
                out.append(ShareEvent(cur.day, nice))
    return out


def since(events: list[ShareEvent], after: date) -> tuple[float, list[ShareEvent]]:
    """(combined factor, the events) for share changes with an ex-date after `after`."""
    later = [e for e in events if e.day > after]
    factor = 1.0
    for e in later:
        factor *= e.factor
    return factor, later


def describe(factor: float) -> str:
    """10 -> '10 shares for every 1 held'; 0.1 (a consolidation) -> '1 share for every 10 held'."""
    if factor >= 1:
        n = round(factor, 2)
        return f"{n:g} shares for every 1 held"
    return f"1 share for every {round(1 / factor, 2):g} held"


# --- the exchange's own record of corporate actions settles what the prices only suggest -----

_BONUS = re.compile(r"^\s*Bonus\s+(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)\s*$", re.I)
_FACE = re.compile(r"From\s+R[se]\.?\s*([0-9.]+)\s*/?-?.*?To\s+R[se]\.?\s*([0-9.]+)", re.I)
_NO_CHANGE = ("demerger", "scheme of arrangement", "rights", "buy back", "buyback", "amalgamation")


def share_change(subject: str) -> float | None:
    """New shares per old from an NSE corporate-action subject.

    'Bonus 2:1' -> 3 (two new for each one held), 'Face Value Split ... From Rs 10/- ... To Re 1/-'
    -> 10, a consolidation the other way round. 1.0 for actions that leave the count alone
    (demerger, rights, buy-back, a preference-share bonus under a scheme). None when the subject
    is not about shares at all (dividends, interest, redemption)."""
    s = subject.strip()
    low = s.lower()
    m = _BONUS.match(s)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        return (a + b) / b if b else None
    if "split" in low or "sub-division" in low or "consolidation" in low:
        m = _FACE.search(s)
        if m and float(m.group(2)):
            return float(m.group(1)) / float(m.group(2))
        return None
    if any(word in low for word in _NO_CHANGE):
        return 1.0
    return None


@dataclass(frozen=True)
class Resolved:
    day: date
    factor: float
    confirmed: bool  # True when the exchange's corporate-action record says so
    subject: str | None = None


def resolve(events: list[ShareEvent], actions: dict[date, list[str]]) -> list[Resolved]:
    """Price-detected share changes, settled by the corporate actions recorded for the same day.

    A split or bonus on record gives the exact factor (prices can misread one that fell on a big
    day); a demerger or rights issue on record means the count did not change, so the event is
    dropped; with nothing on record the price event stays, marked unconfirmed. A split on record
    that the prices did not show is kept as well."""
    out: dict[date, Resolved] = {}
    for e in events:
        subjects = actions.get(e.day, [])
        parsed = [(x, share_change(x)) for x in subjects]
        changes = [(x, f) for x, f in parsed if f is not None and f != 1.0]
        if changes:
            factor = 1.0
            for _, f in changes:
                factor *= f
            out[e.day] = Resolved(e.day, factor, True, "; ".join(x for x, _ in changes))
        elif any(f == 1.0 for _, f in parsed):
            continue  # a demerger or rights issue: the price fell, the share count did not change
        else:
            out[e.day] = Resolved(e.day, e.factor, False)
    for day, subjects in actions.items():
        if day in out:
            continue
        changes = [(x, share_change(x)) for x in subjects]
        changes = [(x, f) for x, f in changes if f is not None and f != 1.0]
        if changes:
            factor = 1.0
            for _, f in changes:
                factor *= f
            out[day] = Resolved(day, factor, True, "; ".join(x for x, _ in changes))
    return sorted(out.values(), key=lambda r: r.day)
