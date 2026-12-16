"""Which sector a company belongs to: NSE's 22 industries, plus config/sectors.yaml for the rest.

NSE's weekly list tags about 750 companies. The file fills in smaller ones in the same words, so
every page that reads `instrument.industry` gets them without knowing where the tag came from.
"""

from dataclasses import dataclass

import yaml

from financial_dashboard.core.settings import settings

# NSE's 22 industries, exactly as its index list spells them. A typo in the file must fail, not
# quietly make a 23rd sector with one company in it.
NSE_SECTORS = frozenset(
    {
        "Automobile and Auto Components",
        "Capital Goods",
        "Chemicals",
        "Construction",
        "Construction Materials",
        "Consumer Durables",
        "Consumer Services",
        "Diversified",
        "Fast Moving Consumer Goods",
        "Financial Services",
        "Forest Materials",
        "Healthcare",
        "Information Technology",
        "Media Entertainment & Publication",
        "Metals & Mining",
        "Oil Gas & Consumable Fuels",
        "Power",
        "Realty",
        "Services",
        "Telecommunication",
        "Textiles",
        "Utilities",
    }
)


@dataclass(frozen=True)
class FiledSector:
    isin: str
    symbol: str
    sector: str
    like: str
    check: bool = False  # a judgement call: the business is mixed or sources disagree


def parse(text: str) -> dict[str, FiledSector]:
    """ISIN -> entry. Raises on an unknown sector or a company listed twice. Pure."""
    out: dict[str, FiledSector] = {}
    for r in (yaml.safe_load(text) or {}).get("sectors") or []:
        e = FiledSector(r["isin"], r["symbol"], r["sector"], r["like"], bool(r.get("check")))
        if e.sector not in NSE_SECTORS:
            raise ValueError(f"sectors.yaml: {e.symbol} has {e.sector!r}, not an NSE sector")
        if e.isin in out:
            raise ValueError(f"sectors.yaml: {e.symbol} is listed twice")
        out[e.isin] = e
    return out


def load() -> dict[str, FiledSector]:
    return parse((settings.config_dir / "sectors.yaml").read_text(encoding="utf-8"))


def sector_of(isin: str, name: str | None, industry: str | None) -> str | None:
    """The sector a page shows. Fund units (ISIN INF...) are not companies and have none of
    their own: a gold or silver fund is the metal, any other is a fund."""
    if not isin.startswith("INF"):
        return industry
    low = (name or "").lower()
    return "Gold" if "gold" in low else "Silver" if "silver" in low else "Index fund"
