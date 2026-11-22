"""Holdings import, the parts that touch config, files and the database.

The parsing is in portfolio/importer.py. Here: the broker list from config/brokers.yaml, the
column choices remembered per broker in data/import_mappings.json, the company lookup, and the
preview the page shows before anything is written.
"""

import json
from functools import cache

import yaml
from sqlalchemy import select

from financial_dashboard.core.settings import settings
from financial_dashboard.db.models import Instrument
from financial_dashboard.db.session import session
from financial_dashboard.portfolio import importer as imp

MAX_PREVIEW_ROWS = 2000


@cache
def _config() -> dict:
    return yaml.safe_load((settings.config_dir / "brokers.yaml").read_text(encoding="utf-8"))


def _mappings_path():
    return settings.data_dir / "import_mappings.json"


def _saved() -> dict[str, dict[str, str]]:
    """broker -> {field: header name}, as chosen on the last import from that broker."""
    path = _mappings_path()
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, ValueError):
        return {}


def remember(broker: str, headers: list[str], mapping: dict[str, int | None]) -> None:
    """Keep the columns used, by header name, so the next file from this broker maps itself."""
    saved = _saved()
    saved[broker] = {
        f: headers[i] for f, i in mapping.items() if i is not None and i < len(headers)
    }
    path = _mappings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8")


def brokers() -> list[dict]:
    saved = _saved()
    return [
        {"key": b["key"], "label": b["label"], "remembered": b["key"] in saved}
        for b in _config()["brokers"]
    ]


def _broker(key: str) -> dict:
    found = next((b for b in _config()["brokers"] if b["key"] == key), None)
    if found is None:
        raise ValueError(f"unknown broker {key!r}")
    return found


def _known_names() -> set[str]:
    return {imp.norm_header(a) for names in _config()["fields"].values() for a in names}


def _lookup() -> imp.Lookup:
    with session() as s:
        rows = s.execute(
            select(
                Instrument.isin,
                Instrument.nse_symbol,
                Instrument.bse_symbol,
                Instrument.bse_scrip_cd,
                Instrument.name,
            )
        ).all()
    lk = imp.Lookup()
    by_name: dict[str, list[tuple[int, str]]] = {}
    for isin, nse, bse, scrip, name in rows:
        lk.isins.add(isin)
        if nse:
            lk.nse[nse.upper()] = isin
        if bse:
            lk.bse.setdefault(bse.upper(), isin)
        if scrip:
            lk.scrip[str(scrip)] = isin
        key = imp.norm_name(name)
        if key:
            # a name is often shared by a company's normal share and its partly-paid or rights
            # version: prefer the one listed on NSE, then the normal equity ISIN (INE...)
            by_name.setdefault(key, []).append((2 * bool(nse) + isin.startswith("INE"), isin))
    for key, found in by_name.items():
        found.sort(reverse=True)
        # still shared after that: no match at all, because a wrong match is worse than asking
        if len(found) == 1 or found[0][0] > found[1][0]:
            lk.names[key] = found[0][1]
    return lk


def preview(broker: str, text: str, mapping: dict[str, str | None] | None = None) -> dict:
    """Read the file and say what would be imported, row by row. Writes nothing.

    `mapping` (field -> header name) is the person's own choice of columns; without it the
    columns remembered for this broker are used, and then the importer's guess."""
    b = _broker(broker)
    headers, rows, header_line = imp.read_table(text, _known_names())
    guess = imp.guess_mapping(headers, _config()["fields"], b.get("prefer"))
    chosen = mapping if mapping is not None else _saved().get(broker)
    source = "yours" if mapping is not None else "remembered" if chosen else "guessed"
    cols = dict(guess)
    if chosen:
        for f in imp.FIELDS:
            name = chosen.get(f)
            if name in headers:
                cols[f] = headers.index(name)
            elif mapping is not None:
                cols[f] = None  # the person chose "none" for this column
            # else: a remembered column this file does not have keeps the guess, so a broker
            # renaming one column never makes the import worse than having no memory at all
    parsed = imp.parse_rows(rows[:MAX_PREVIEW_ROWS], cols, header_line)
    lk = _lookup()
    with session() as s:
        info = {
            i.isin: (i.nse_symbol or i.bse_symbol or i.isin, i.name)
            for i in s.scalars(select(Instrument))
        }
    out_rows = []
    for p in parsed:
        isin, how = imp.resolve(p, lk) if not p.skip else (None, None)
        status = "skip" if p.skip else "bad" if p.problem else "ok" if isin else "unmatched"
        out_rows.append(
            {
                "line": p.line,
                "given": p.symbol or p.isin or p.name,
                "given_name": p.name,
                "qty": p.qty,
                "buy_price": p.price,
                "buy_date": p.buy_date.isoformat() if p.buy_date else None,
                "isin": isin,
                "symbol": info.get(isin, (None, None))[0] if isin else None,
                "name": info.get(isin, (None, None))[1] if isin else None,
                "matched_by": how,
                "status": status,
                "problem": p.problem
                if p.problem
                else None
                if isin or p.skip
                else "company not found",
            }
        )
    counts = {
        k: sum(1 for r in out_rows if r["status"] == k) for k in ("ok", "unmatched", "bad", "skip")
    }
    return {
        "broker": broker,
        "headers": headers,
        "header_line": header_line,
        "mapping": {f: (headers[i] if i is not None else None) for f, i in cols.items()},
        "mapping_source": source,
        "rows": out_rows,
        "counts": counts,
        "truncated": len(rows) > MAX_PREVIEW_ROWS,
    }
