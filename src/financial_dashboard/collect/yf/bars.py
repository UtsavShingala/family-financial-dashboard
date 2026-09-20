"""Intraday 5-minute bars from Yahoo for a handful of symbols. Only for filings that passed stage 1.

Yahoo keeps 5m bars for 60 days, so each fetch pulls the whole window and we keep the union.
"""

import logging
from datetime import datetime

import polars as pl
import yfinance as yf

from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

INTERVAL = "5m"
PERIOD = "60d"


def bars_path(symbol: str):
    return settings.raw_dir / "yf" / INTERVAL / f"{symbol}.parquet"


def fetch_5m(symbol: str) -> pl.DataFrame | None:
    """Fetch the last 60 days of 5m bars, merge with what is on disk, return the merged frame.

    Never raises: a Yahoo hiccup on one symbol must not stop the filing pipeline.
    """
    try:
        hist = yf.Ticker(f"{symbol}.NS").history(
            period=PERIOD, interval=INTERVAL, auto_adjust=False
        )
        if hist is None or hist.empty:
            log.info("yf %s: no bars", symbol)
            return None
        hist = hist.reset_index()
        ts_col = "Datetime" if "Datetime" in hist.columns else hist.columns[0]
        ts = hist[ts_col].dt.tz_convert("Asia/Kolkata").dt.to_pydatetime().tolist()
        n = len(ts)
        df = pl.DataFrame(
            {
                "symbol": [symbol] * n,
                "ts": ts,
                "open": hist["Open"].astype(float).tolist(),
                "high": hist["High"].astype(float).tolist(),
                "low": hist["Low"].astype(float).tolist(),
                "close": hist["Close"].astype(float).tolist(),
                "volume": hist["Volume"].astype(float).tolist(),
                "fetched_at": [datetime.now()] * n,
            }
        )
        path = bars_path(symbol)
        if path.exists():
            old = pl.read_parquet(path)
            df = pl.concat([old, df]).unique(subset=["symbol", "ts"], keep="last").sort("ts")
        path.parent.mkdir(parents=True, exist_ok=True)
        df.write_parquet(path)
        log.info("yf %s: %d bars on disk", symbol, len(df))
        return df
    except Exception as exc:
        log.warning("yf %s failed: %s", symbol, exc)
        return None
