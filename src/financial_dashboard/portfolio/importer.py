"""Holdings import from any broker's CSV export. Pure: text in, rows out, no database.

Brokers all export holdings differently: some put account details above the table, some use
";" or tabs, numbers come as "1,234.50" or "₹ 1,234.50", the company may be an ISIN, a symbol
with "-EQ" on it, a BSE code or only a name. So nothing here is per broker: the header row is
found by looking for known column names, columns are matched by name (a broker's preferred
names first), and the caller can override any column. Each row is then matched to a company in
the order ISIN, NSE symbol, BSE symbol, BSE code, exact company name.
"""

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime

FIELDS = ("isin", "symbol", "name", "qty", "price", "buy_date")
HEADER_SEARCH_ROWS = 40
MIN_PREFIX_ALIAS = 5  # shorter names ("qty", "date") must match a header exactly
ISIN_RE = re.compile(r"^IN[A-Z0-9]{10}$")
DATE_FORMATS = (
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y-%m-%d",
    "%d-%b-%Y",
    "%d %b %Y",
    "%d-%b-%y",
    "%d/%m/%y",
    "%d.%m.%Y",
)
SYMBOL_JUNK = re.compile(r"^(NSE|BSE)[:\s-]+|[-.\s](EQ|BE|BZ|SM|ST|NS|BO)$")
NAME_JUNK = re.compile(r"\b(limited|ltd|the|co|company|corporation|corp|india|inc)\b")


def norm_header(text: str) -> str:
    """'Avg. Cost (Rs)' -> 'avgcost': lower case, no brackets, letters and digits only."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\(.*?\)|\[.*?\]", "", text.lower()))


def read_table(text: str, known: set[str]) -> tuple[list[str], list[list[str]], int]:
    """(headers, data rows, line number of the header). The header is the row among the first
    40 that holds the most known column names; account details above it are skipped."""
    text = text.lstrip("﻿")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","
    rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text), delimiter=delimiter)]
    best, best_hits = None, 1  # a header needs at least two known names
    for i, row in enumerate(rows[:HEADER_SEARCH_ROWS]):
        hits = sum(1 for c in row if c and norm_header(c) in known)
        if hits > best_hits:
            best, best_hits = i, hits
    if best is None:  # nothing recognised: the first row with two or more filled cells
        best = next((i for i, r in enumerate(rows) if sum(1 for c in r if c) >= 2), 0)
    headers = rows[best] if rows else []
    data = [r for r in rows[best + 1 :] if any(c for c in r)]
    return headers, data, best + 1


def guess_mapping(
    headers: list[str], fields: dict[str, list[str]], prefer: dict[str, list[str]] | None = None
) -> dict[str, int | None]:
    """field -> column index. Exact names first (the broker's preferred ones before the common
    ones), then a header that starts with a long enough name. A column is used once."""
    normed = [norm_header(h) for h in headers]
    aliases = {
        f: [norm_header(a) for a in [*(prefer or {}).get(f, []), *fields.get(f, [])]]
        for f in FIELDS
    }
    used: set[int] = set()
    out: dict[str, int | None] = dict.fromkeys(FIELDS)
    # Exact names for every field first, prefixes only after: otherwise "Scrip Name" is taken
    # as the symbol by its "scrip" prefix before the name column gets its exact match.
    for exact in (True, False):
        for f in FIELDS:
            if out[f] is not None:
                continue
            out[f] = next(
                (
                    i
                    for a in aliases[f]
                    if exact or len(a) >= MIN_PREFIX_ALIAS
                    for i, h in enumerate(normed)
                    if i not in used and (h == a if exact else h.startswith(a))
                ),
                None,
            )
            if out[f] is not None:
                used.add(out[f])
    return out


def parse_number(text: str | None) -> float | None:
    """'₹ 1,234.50' -> 1234.5, '(12)' -> -12, '' or '-' -> None."""
    if text is None:
        return None
    t = re.sub(r"(?i)rs\.?|inr|₹|,|\s", "", text)
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    if t in ("", "-", "--", "NA", "na", "N/A"):
        return None
    try:
        v = float(t)
    except ValueError:
        return None
    return -v if neg else v


def parse_date(text: str | None) -> date | None:
    t = (text or "").strip()
    if not t:
        return None
    t = t.split(" ")[0] if re.match(r"^\d{4}-\d{2}-\d{2}[ T]", t) else t
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            continue
    return None


def clean_symbol(text: str | None) -> str | None:
    """'NSE:TATAPOWER-EQ' -> 'TATAPOWER'."""
    t = (text or "").strip().upper()
    for _ in range(2):  # a prefix and a suffix can both be there
        t = SYMBOL_JUNK.sub("", t).strip()
    return t or None


def norm_name(text: str | None) -> str:
    """'Tata Power Company Ltd.' -> 'tatapower': for matching names written differently."""
    t = (text or "").lower().replace("&", " and ")
    t = NAME_JUNK.sub(" ", re.sub(r"[^a-z0-9& ]", " ", t))
    return re.sub(r"\s+", "", t)


@dataclass
class ParsedRow:
    line: int
    isin: str | None = None
    symbol: str | None = None
    name: str | None = None
    qty: float | None = None
    price: float | None = None
    buy_date: date | None = None
    problem: str | None = None  # why it cannot be imported as it stands
    skip: bool = False  # a total line or a sold-out row: shown, never imported


def parse_rows(
    rows: list[list[str]], mapping: dict[str, int | None], first_line: int
) -> list[ParsedRow]:
    def cell(r: list[str], f: str) -> str | None:
        i = mapping.get(f)
        return r[i].strip() if i is not None and i < len(r) and r[i].strip() else None

    out = []
    for n, r in enumerate(rows):
        isin = (cell(r, "isin") or "").upper() or None
        p = ParsedRow(
            line=first_line + 1 + n,
            isin=isin if isin and ISIN_RE.match(isin) else None,
            symbol=clean_symbol(cell(r, "symbol")),
            name=cell(r, "name"),
            qty=parse_number(cell(r, "qty")),
            price=parse_number(cell(r, "price")),
            buy_date=parse_date(cell(r, "buy_date")),
        )
        label = (p.symbol or p.name or "").lower()
        if not (p.isin or p.symbol or p.name):
            continue  # a blank or decorative line
        if label.startswith(("total", "grand total", "net total")):
            p.skip, p.problem = True, "a total line"
        elif p.qty is None:
            p.problem = "no quantity"
        elif p.qty <= 0:
            p.skip, p.problem = True, "quantity is zero (sold)"
        elif p.price is None or p.price <= 0:
            p.problem = "no buy price"
        out.append(p)
    return out


@dataclass
class Lookup:
    """Ways to find a company's ISIN from what a broker writes."""

    isins: set[str] = field(default_factory=set)
    nse: dict[str, str] = field(default_factory=dict)  # NSE symbol -> ISIN
    bse: dict[str, str] = field(default_factory=dict)  # BSE symbol -> ISIN
    scrip: dict[str, str] = field(default_factory=dict)  # BSE code -> ISIN
    names: dict[str, str] = field(
        default_factory=dict
    )  # normalised name -> ISIN, unique names only


def resolve(row: ParsedRow, lk: Lookup) -> tuple[str | None, str | None]:
    """(ISIN, how it was matched) or (None, None)."""
    if row.isin and row.isin in lk.isins:
        return row.isin, "ISIN"
    s = row.symbol
    if s:
        if s in lk.nse:
            return lk.nse[s], "NSE symbol"
        if s in lk.bse:
            return lk.bse[s], "BSE symbol"
        if s.isdigit() and s in lk.scrip:
            return lk.scrip[s], "BSE code"
    for text in (row.name, row.symbol):
        key = norm_name(text)
        if key and key in lk.names:
            return lk.names[key], "company name"
    return None, None
