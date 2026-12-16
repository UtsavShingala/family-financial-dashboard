"""What people call a sector, and which of NSE's 22 it is. Pure."""

import re

from financial_dashboard.normalise.sectors import NSE_SECTORS

_WORDS = {
    "Financial Services": r"banks?|banking|bankon|financials?|finance|nbfcs?|insurance|lenders?",
    "Information Technology": r"i\.?t\.?|it sector|tech|technology|software",
    "Power": r"power|electricity|bijli|utilities",
    "Healthcare": r"pharma\w*|health ?care|hospitals?|medicines?|dawai",
    "Automobile and Auto Components": r"autos?|automobiles?|cars?|vehicles?|auto parts",
    "Metals & Mining": r"metals?|steel sector|mining|steel",
    "Fast Moving Consumer Goods": r"fmcg|consumer goods|consumer staples|staples",
    "Capital Goods": r"capital goods|engineering|defen[cs]e|industrials?",
    "Realty": r"realty|real estate|property",
    "Oil Gas & Consumable Fuels": r"oil (?:and|&|n) gas|oil|energy|petrol\w*|gas",
    "Telecommunication": r"telecom\w*",
    "Chemicals": r"chemicals?",
    "Construction": r"construction|infra\w*",
    "Construction Materials": r"cement",
    "Textiles": r"textiles?|kapda",
    "Media Entertainment & Publication": r"media|entertainment",
    "Consumer Durables": r"(?:consumer )?durables?|appliances",
    "Consumer Services": r"consumer services|retail sector|hotels?|travel",
    "Services": r"services sector|logistics",
}
assert set(_WORDS) <= NSE_SECTORS
_RX = {name: re.compile(rf"\b(?:{w})\b") for name, w in _WORDS.items()}
ANY = "|".join(_WORDS.values())  # for the routing words of agents that answer about sectors


def sectors_in(norm: str) -> list[str]:
    """NSE sectors a normalised question names, in the order they appear."""
    # "it" is also a pronoun: it counts as the sector only next to a word that makes it one
    it = re.search(
        r"\b(?:in|mera|nifty|bank and|of|if|agar) it\b(?= (?:sector|stocks?|shares?|falls?|crash|"
        r"drops?|companies|wale|mein|me|girega|down|\d))|\bit (?:sector|stocks?|shares?|companies|"
        r"wale|pack|index|holdings?|mein)\b|\bnifty it\b|\bin it$|\bit (?:and|&|or|vs|ya) \w+",
        norm,
    )
    found = []
    for name, rx in _RX.items():
        for m in rx.finditer(norm):
            if m.group() in ("it", "i.t.", "i.t") and not it:
                continue
            found.append((m.start(), name))
            break
    return [name for _, name in sorted(found)]
