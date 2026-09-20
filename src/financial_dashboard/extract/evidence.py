"""The hallucination guard. A value the model cannot point at in the filing is discarded.

Comparison ignores whitespace, case and typographic quote/dash variants: PDF text extraction
mangles spacing, and models tend to 'repair' it when quoting. Nothing else is forgiven.
"""

import re
import unicodedata

_TRANSLATE = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "–": "-",
        "—": "-",
        "−": "-",
        " ": " ",
        "�": "",  # replacement char left by lossy PDF decoding
    }
)
_WS = re.compile(r"\s+")
_DIGITS = re.compile(r"\d[\d,]*(?:\.\d+)?")


def squash(text: str) -> str:
    """Canonical form for containment checks: NFKC, unified quotes/dashes, no whitespace, lower."""
    t = unicodedata.normalize("NFKC", text or "").translate(_TRANSLATE)
    return _WS.sub("", t).lower()


def is_verbatim(quote: str | None, source: str) -> bool:
    """True when `quote` occurs in `source` (whitespace/case/quote-insensitive). Min 8 chars."""
    q = squash(quote or "")
    return len(q) >= 8 and q in squash(source)


def _numbers(text: str) -> set[float]:
    out: set[float] = set()
    for m in _DIGITS.findall(text or ""):
        try:
            out.add(float(m.replace(",", "")))
        except ValueError:
            continue
    return out


def amount_in_quote(amount: float | None, quote: str | None) -> bool:
    """The number the model reported must literally appear in the quote it gave for it."""
    if amount is None or not quote:
        return False
    return any(abs(n - amount) <= max(1e-6, abs(amount) * 1e-6) for n in _numbers(quote))
