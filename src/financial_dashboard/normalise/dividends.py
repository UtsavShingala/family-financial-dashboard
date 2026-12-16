"""The cash in an NSE dividend subject. Pure; the one place that reads it.

Seen on record: "Interim Dividend - Rs 22.25 Per Share", "Dividend - Re 1 Per Sh",
"Interim Dividend - Rs 10 Per Share Special Dividend - Rs 66 Per Share" (TCS, Jan 2025: 76 in all),
"Dividend - Rs 8.35 Per Share & Special Dividend - Rs 3.35 Per Share".
"""

import re

_AMOUNT = re.compile(
    r"(?:\b(?:Rs|Re|INR)\.?|₹)\s*([0-9]+(?:\.[0-9]+)?)\s*(?:/-)?\s*Per\s+Sh(?:are)?\b", re.I
)


def dividend_per_share(subject: str | None) -> float | None:
    """Rupees a share, every part of the line added up. None for anything that is not a cash
    dividend with an amount (a bonus, a split, a dividend with no figure)."""
    text = subject or ""
    if "divid" not in text.lower():
        return None
    parts = [float(x) for x in _AMOUNT.findall(text)]
    return round(sum(parts), 4) if parts else None
