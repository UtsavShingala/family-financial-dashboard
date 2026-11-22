"""NSE end-of-day files: the delivery file (OHLC, VWAP, delivery) and the UDiFF bhavcopy (ISIN map).

The delivery file is the primary price source. UDiFF has no VWAP and no delivery, so it is used
only to map symbol -> ISIN. Both are kept forever under data/eod/.
"""

import io
import logging
import zipfile
from datetime import date, datetime

import polars as pl

from financial_dashboard.collect.nse.client import NseClient
from financial_dashboard.core.http import save_raw
from financial_dashboard.core.routes import route
from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

EQUITY_SERIES = {"EQ", "BE", "BZ", "SM", "ST"}  # SM/ST = SME platform


def delivery_path(day: date):
    return settings.data_dir / "eod" / "delivery" / f"{day.isoformat()}.csv"


def bhavcopy_path(day: date):
    return settings.data_dir / "eod" / "bhavcopy" / f"{day.isoformat()}.csv.zip"


def file_day(data: bytes) -> date | None:
    """The trading day written inside a delivery file (DATE1 of the first row), or None."""
    lines = data.split(b"\n", 2)
    if len(lines) < 2:
        return None
    header = [h.strip() for h in lines[0].decode("utf-8", "replace").split(",")]
    cells = [c.strip() for c in lines[1].decode("utf-8", "replace").split(",")]
    if "DATE1" not in header or len(cells) <= header.index("DATE1"):
        return None
    try:
        return datetime.strptime(cells[header.index("DATE1")], "%d-%b-%Y").date()
    except ValueError:
        return None


def fetch_delivery(day: date, client: NseClient | None = None) -> bytes | None:
    """Download sec_bhavdata_full for the day. None if not published yet (holiday / too early).

    On a holiday NSE can answer with the previous session's file under the holiday's name, so a
    file only counts when the date written inside it is the day that was asked for.
    """
    path = delivery_path(day)
    if path.exists():
        data = path.read_bytes()
        if file_day(data) == day:
            return data
        log.warning("delivery file %s holds %s, discarding it", path.name, file_day(data))
        path.unlink()
        return None
    own = client is None
    client = client or NseClient()
    try:
        url = route("archives", "delivery").format(ddmmyyyy=day.strftime("%d%m%Y"))
        data = client.get_bytes(url)
    finally:
        if own:
            client.close()
    if data is None or not data.startswith(b"SYMBOL"):
        log.info("delivery file not available for %s", day)
        return None
    if file_day(data) != day:
        log.info("delivery file for %s holds %s: market was closed", day, file_day(data))
        return None
    save_raw(path, data)
    return data


def fetch_bhavcopy(day: date, client: NseClient | None = None) -> bytes | None:
    path = bhavcopy_path(day)
    if path.exists():
        return path.read_bytes()
    own = client is None
    client = client or NseClient()
    try:
        url = route("archives", "bhavcopy").format(yyyymmdd=day.strftime("%Y%m%d"))
        data = client.get_bytes(url)
    finally:
        if own:
            client.close()
    if data is None or not data.startswith(b"PK"):
        log.info("bhavcopy not available for %s", day)
        return None
    save_raw(path, data)
    return data


def parse_delivery(data: bytes, day: date) -> pl.DataFrame:
    """Normalised daily bars. Headers and values carry leading spaces; '-' means null."""
    df = pl.read_csv(io.BytesIO(data), infer_schema_length=0)
    df = df.rename({c: c.strip() for c in df.columns})
    expected = {
        "SYMBOL",
        "SERIES",
        "CLOSE_PRICE",
        "AVG_PRICE",
        "TTL_TRD_QNTY",
        "DELIV_QTY",
        "DELIV_PER",
    }
    missing = expected - set(df.columns)
    if missing:
        raise ValueError(f"delivery file schema changed, missing {missing}")
    df = df.with_columns([pl.col(c).str.strip_chars() for c in df.columns])
    df = df.filter(pl.col("SERIES").is_in(EQUITY_SERIES))
    num = lambda c: pl.col(c).replace("-", None).cast(pl.Float64, strict=False)  # noqa: E731
    return df.select(
        symbol=pl.col("SYMBOL"),
        series=pl.col("SERIES"),
        date=pl.lit(day),
        prev_close=num("PREV_CLOSE"),
        open=num("OPEN_PRICE"),
        high=num("HIGH_PRICE"),
        low=num("LOW_PRICE"),
        last=num("LAST_PRICE"),
        close=num("CLOSE_PRICE"),
        vwap=num("AVG_PRICE"),
        volume=num("TTL_TRD_QNTY"),
        turnover_lacs=num("TURNOVER_LACS"),
        trades=num("NO_OF_TRADES"),
        deliv_qty=num("DELIV_QTY"),
        deliv_pct=num("DELIV_PER"),
    )


def parse_legacy_bhavcopy(data: bytes, day: date) -> pl.DataFrame:
    """Daily bars from NSE's older CM bhavcopy zip (published until July 2024), in the same
    shape as parse_delivery but without delivery or average price. Used where the delivery file
    for a day is unreadable: NSE served 8 Aug 2022's as an Excel file under a .csv name."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        raw = z.read(z.namelist()[0])
    df = pl.read_csv(io.BytesIO(raw), infer_schema_length=0)
    df = df.rename({c: c.strip() for c in df.columns})
    df = df.with_columns([pl.col(c).str.strip_chars() for c in df.columns])
    stamp = df["TIMESTAMP"][0] if df.height else None
    if stamp and datetime.strptime(stamp, "%d-%b-%Y").date() != day:
        raise ValueError(f"bhavcopy holds {stamp}, not {day}")
    df = df.filter(pl.col("SERIES").is_in(EQUITY_SERIES))
    num = lambda c: pl.col(c).replace("-", None).cast(pl.Float64, strict=False)  # noqa: E731
    return df.select(
        symbol=pl.col("SYMBOL"),
        series=pl.col("SERIES"),
        date=pl.lit(day),
        prev_close=num("PREVCLOSE"),
        open=num("OPEN"),
        high=num("HIGH"),
        low=num("LOW"),
        last=num("LAST"),
        close=num("CLOSE"),
        vwap=pl.lit(None, dtype=pl.Float64),
        volume=num("TOTTRDQTY"),
        turnover_lacs=num("TOTTRDVAL") / 1e5,
        trades=num("TOTALTRADES"),
        deliv_qty=pl.lit(None, dtype=pl.Float64),
        deliv_pct=pl.lit(None, dtype=pl.Float64),
    )


def parse_bhavcopy_isins(data: bytes) -> dict[str, str]:
    """symbol -> ISIN for equity series from the UDiFF zip."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        name = z.namelist()[0]
        df = pl.read_csv(z.open(name).read(), infer_schema_length=0)
    if "TckrSymb" not in df.columns or "ISIN" not in df.columns:
        raise ValueError("bhavcopy schema changed: no TckrSymb/ISIN")
    df = df.filter(pl.col("SctySrs").is_in(EQUITY_SERIES))
    return dict(zip(df["TckrSymb"].to_list(), df["ISIN"].to_list(), strict=True))
