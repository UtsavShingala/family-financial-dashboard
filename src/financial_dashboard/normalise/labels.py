"""Canonical form of BSE's category / sub-category strings."""

import re

_WS = re.compile(r"\s+")


def normalise_label(value: str | None) -> str:
    """Trim, collapse whitespace, and unify BSE's three 'Corp Action' spellings."""
    if not value:
        return ""
    v = _WS.sub(" ", value).strip()
    if v.replace(".", "").lower() == "corp action":
        return "Corp Action"
    return v
