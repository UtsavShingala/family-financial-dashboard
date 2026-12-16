"""Collector jobs: fetch one source each and upsert it. Logic lives in collect/ and normalise/."""

import logging
import time
from datetime import date, datetime, timedelta
from time import sleep

import numpy as np
import polars as pl
from sqlalchemy import delete, select, update

from financial_dashboard.collect.amfi import nav as amfi_nav
from financial_dashboard.collect.bse import eod as bse_eod
from financial_dashboard.collect.bse import fundamentals
from financial_dashboard.collect.news import rss
from financial_dashboard.collect.nse import (
    eod,
    events,
    flows,
    holidays,
    indices,
    industry,
    shareholding,
    symbols,
)
from financial_dashboard.collect.nse.client import NseClient
from financial_dashboard.collect.yf import bars as yf_bars
from financial_dashboard.core.http import Client
from financial_dashboard.core.time import IST, today_ist
from financial_dashboard.db.models import (
    BoardMeeting,
    BseDailyBar,
    BulkBlockDeal,
    CorporateAction,
    DailyBar,
    ExpectedMoveRecord,
    Fundamental,
    Holding,
    Holiday,
    IndexClose,
    IndexMember,
    Instrument,
    IntradayBar,
    MarketFlow,
    MfNav,
    NewsItem,
    QuarterResult,
    Shareholding,
    SymbolChange,
)
from financial_dashboard.db.session import session, upsert
from financial_dashboard.normalise import instruments as norm_instruments
from financial_dashboard.normalise import sectors as norm_sectors

log = logging.getLogger(__name__)

PAUSE_S = 0.3  # between NSE calls, which are made dozens at a time
BSE_PAUSE_S = 3.0  # between BSE calls: it blocked this machine after a fast run of ~1,000
BSE_GIVE_UP_AFTER = 5  # this many empty answers in a row at the start means BSE is refusing


def last_trading_day(before: date | None = None) -> date:
    d = (before or today_ist()) - timedelta(days=0)
    for _ in range(10):
        if holidays.is_trading_day(d):
            return d
        d -= timedelta(days=1)
    return d


def collect_holidays(year: int | None = None) -> dict:
    rows = holidays.fetch(year)
    with session() as s:
        n = upsert(
            s,
            Holiday,
            [
                {"date": date.fromisoformat(r["date"]), "description": r["description"][:200]}
                for r in rows
            ],
            ["date"],
        )
    return {"upserted": n}


def collect_instruments(day: date | None = None) -> dict:
    day = day or today_ist()
    # the bhavcopy for today appears in the evening; use the last trading day that has one
    nse_day = last_trading_day(day)
    if not eod.bhavcopy_path(nse_day).exists() and eod.fetch_bhavcopy(nse_day) is None:
        nse_day = last_trading_day(nse_day - timedelta(days=1))
    return norm_instruments.refresh(day, nse_day)


def collect_eod(day: date | None = None) -> dict:
    """Delivery file + bhavcopy for the day -> daily_bar. No-op if NSE has not published yet."""
    day = day or today_ist()
    data = eod.fetch_delivery(day)
    if data is None:
        return {"upserted": 0, "note": "not published"}
    df = eod.parse_delivery(data, day)
    isins: dict[str, str] = {}
    raw = eod.fetch_bhavcopy(day)
    if raw:
        isins = eod.parse_bhavcopy_isins(raw)
    rows = [dict(r, isin=isins.get(r["symbol"])) for r in df.to_dicts()]
    with session() as s:
        n = upsert(s, DailyBar, rows, ["symbol", "date"])
    return {"upserted": n, "date": day.isoformat()}


def bse_only_isins(s) -> set[str]:
    """Companies we know that NSE does not list. Everything else already has an NSE price, and
    storing both would double the price table to say the same thing twice."""
    return set(
        s.scalars(select(Instrument.isin).where(Instrument.nse_symbol.is_(None))).all()
    ) | set(s.scalars(select(Holding.isin)).all())


def collect_bse_eod(day: date | None = None) -> dict:
    """BSE's closing prices for the day, kept for the companies NSE does not list.

    Five of the family's holdings are BSE-only, and a company with no price is silently left out
    of what the portfolio is worth, out of profit, and out of every rule that reads a price.
    """
    day = day or today_ist()
    data = bse_eod.fetch(day)
    if data is None:
        return {"upserted": 0, "note": "not published", "date": day.isoformat()}
    parsed = bse_eod.parse(data, day)
    with session() as s:
        wanted = bse_only_isins(s)
        rows = [r for r in parsed if r["isin"] in wanted]
        n = upsert(s, BseDailyBar, rows, ["scrip_cd", "date"])
    return {"upserted": n, "in_file": len(parsed), "date": day.isoformat()}


def collect_industries() -> dict:
    """Industry per company from NSE's index list, then config/sectors.yaml for those not on it."""
    by_isin = industry.fetch()
    with session() as s:
        known = set(s.scalars(select(Instrument.isin).where(Instrument.isin.in_(by_isin))))
        rows = [{"isin": i, "industry": ind[:120]} for i, ind in by_isin.items() if i in known]
        # an UPDATE by primary key, not an upsert: an INSERT ... ON CONFLICT would demand every
        # required column (name, ...) even though each of these rows already exists
        if rows:
            s.execute(update(Instrument), rows)
        filled = _apply_sector_file(s, listed=set(by_isin))
    return {"upserted": len(rows), "listed": len(by_isin), "from_file": filled}


def _apply_sector_file(s, listed: set[str] | None = None) -> int:
    """Write config/sectors.yaml's sectors. NSE's tag wins: companies on its list (`listed`, or
    without it any company already tagged differently by NSE) are left alone."""
    entries = norm_sectors.load()
    now = dict(
        s.execute(
            select(Instrument.isin, Instrument.industry).where(Instrument.isin.in_(entries))
        ).all()
    )
    rows = [
        {"isin": isin, "industry": entries[isin].sector}
        for isin, current in now.items()
        if (isin not in listed if listed is not None else current is None)
        and current != entries[isin].sector
    ]
    if rows:
        s.execute(update(Instrument), rows)
    return len(rows)


def apply_sector_file() -> dict:
    """After editing config/sectors.yaml: fill the sectors without asking NSE for anything, and
    name the holdings that still have none."""
    with session() as s:
        filled = _apply_sector_file(s)
        missing = s.scalars(
            select(Instrument.name)
            .join(Holding, Holding.isin == Instrument.isin)
            .where(Instrument.industry.is_(None), Instrument.isin.like("INE%"))
            .distinct()
        ).all()
    return {"filled": filled, "holdings_without_a_sector": sorted(missing)}


def collect_flows() -> dict:
    """FII and DII buying and selling for the day. NSE serves only the latest day, so the
    history exists because we keep it."""
    rows = flows.fetch()
    with session() as s:
        n = upsert(s, MarketFlow, rows, ["date", "category"])
    return {"upserted": n, "days": sorted({str(r["date"]) for r in rows})}


def collect_shareholding() -> dict:
    """Promoter and public holdings, quarter by quarter, for the family's own companies.
    Filed once a quarter, so weekly is often enough to catch a new one."""
    with session() as s:
        targets = list(
            dict.fromkeys(
                s.execute(
                    select(Instrument.nse_symbol, Instrument.isin)
                    .join(Holding, Holding.isin == Instrument.isin)
                    .where(Instrument.nse_symbol.is_not(None))
                ).all()
            )
        )
    rows: list[dict] = []
    with NseClient() as c:
        for symbol, isin in targets:
            try:
                rows.extend(shareholding.fetch(symbol, isin, c))
            except Exception as exc:  # one company must not stop the rest
                log.warning("shareholding %s: %s", symbol, exc)
            sleep(PAUSE_S)
    with session() as s:
        n = upsert(s, Shareholding, rows, ["isin", "as_of"])
    return {"companies": len(targets), "quarters": n}


def _fundamental_targets(s, wide: bool) -> list[tuple[str, str]]:
    """(isin, BSE scrip code) to ask about: what the family holds, and - monthly - the Nifty 500,
    which is what makes an industry comparison possible."""
    q = select(Instrument.isin, Instrument.bse_scrip_cd).where(Instrument.bse_scrip_cd.is_not(None))
    if wide:
        q = q.join(IndexMember, IndexMember.isin == Instrument.isin).where(
            IndexMember.index_key == "nifty500"
        )
    else:
        q = q.join(Holding, Holding.isin == Instrument.isin)
    return list(dict.fromkeys(s.execute(q).all()))


def _collect_fundamentals(wide: bool) -> dict:
    today = today_ist()
    with session() as s:
        targets = _fundamental_targets(s, wide)
    rows, missing = [], 0
    with Client(referer=fundamentals.REFERER) as c:
        for k, (isin, code) in enumerate(targets):
            if k:
                sleep(BSE_PAUSE_S)  # after a refusal too, or a block turns into a burst
            data = fundamentals.fetch(code, c)
            if data is None or (data.get("pe") is None and data.get("eps") is None):
                missing += 1
                if not rows and missing >= BSE_GIVE_UP_AFTER:
                    raise RuntimeError(
                        f"BSE answered nothing for the first {missing} companies; "
                        "it is probably refusing this machine, so the rest were not asked"
                    )
                continue
            rows.append({"isin": isin, "as_of": today} | data)
    if targets and not rows:
        raise RuntimeError(f"BSE gave figures for none of {len(targets)} companies")
    with session() as s:
        n = upsert(s, Fundamental, rows, ["isin", "as_of"])
    return {"asked": len(targets), "stored": n, "no_figures": missing}


def collect_fundamentals() -> dict:
    """P/E and the rest for the family's own holdings. Weekly: EPS moves once a quarter."""
    return _collect_fundamentals(wide=False)


def collect_fundamentals_wide() -> dict:
    """The same for the Nifty 500, so a holding can be compared with its industry. Monthly."""
    return _collect_fundamentals(wide=True)


def collect_index_members() -> dict:
    """Which companies are in which NSE index. Each index's list is replaced whole, so a company
    dropped from the Nifty 50 stops being in it here too."""
    lists = indices.fetch_all()
    today = today_ist()
    counts = {}
    with session() as s:
        for key, members in lists.items():
            s.execute(delete(IndexMember).where(IndexMember.index_key == key))
            s.add_all(
                IndexMember(index_key=key, isin=isin, symbol=sym, as_of=today)
                for isin, sym in members.items()
            )
            counts[key] = len(members)
    return {"indexes": len(counts), "members": counts}


def collect_board_meetings(day: date | None = None) -> dict:
    day = day or today_ist()
    rows = events.fetch_board_meetings(day)
    recs = [
        {
            "symbol": r["symbol"],
            "isin": r["isin"],
            "company": (r["company"] or "")[:200],
            "meeting_date": date.fromisoformat(r["meeting_date"]),
            "purpose": (r["purpose"] or "")[:300],
            "description": (r["description"] or "")[:2000],
            "intimated_at": r["intimated_at"],
            "attachment": (r["attachment"] or "")[:400] or None,
        }
        for r in rows
    ]
    with session() as s:
        n = upsert(s, BoardMeeting, recs, ["symbol", "meeting_date", "purpose"])
    return {"upserted": n}


def collect_index_closes(day: date | None = None) -> dict:
    """Every NSE index's close for the last session: one small file. Skips a day already stored,
    so the evening retry asks NSE only when the first try got nothing."""
    from financial_dashboard.collect.nse import index_close

    day = day or last_trading_day(today_ist())
    with session() as s:
        if s.scalar(select(IndexClose.date).where(IndexClose.date == day).limit(1)):
            return {"date": day.isoformat(), "upserted": 0, "note": "already stored"}
    data = index_close.fetch(day)
    if data is None:
        return {"date": day.isoformat(), "upserted": 0, "note": "no file yet"}
    rows = index_close.parse(data, day)
    with session() as s:
        n = upsert(s, IndexClose, rows, ["index_name", "date"]) if rows else 0
    return {"date": day.isoformat(), "indices": len(rows), "upserted": n}


RESULTS_PAUSE_S = 3.0


def collect_results(sleep=time.sleep, symbols: list[str] | None = None) -> dict:
    """EPS, P/E and net margin for the holdings from NSE's quarterly results (BSE refuses us).

    Per company: one request for its results list, then the XBRL of each of the last four
    quarters not already stored. Consolidated figures when all four quarters have them, else
    standalone. Writes one `fundamental` row per company for today; ROE is left empty because
    quarterly filings carry no equity. Agreed with Utsav on 22 Nov 2026: holdings only,
    about 380 requests a quarter."""
    from financial_dashboard.collect.nse import results

    today = today_ist()
    with session() as s:
        held = s.execute(
            select(Instrument.isin, Instrument.nse_symbol)
            .join(Holding, Holding.isin == Instrument.isin)
            .where(Instrument.nse_symbol.is_not(None))
            .distinct()
        ).all()
    if symbols:
        held = [(i, sym) for i, sym in held if sym in symbols]
    asked = stored = written = 0
    failed: list[str] = []
    first = True
    with NseClient() as c:
        for isin, sym in held:
            try:
                if not first:
                    sleep(RESULTS_PAUSE_S)
                first = False
                filings = results.parse_list(results.fetch_list(sym, c))
                asked += 1
                announced = results.first_announced(filings)
                for basis in ("consolidated", "standalone"):
                    recent = [f for f in filings if f["basis"] == basis][:4]
                    if len(recent) == 4:
                        break
                with session() as s:
                    have = set(
                        s.scalars(
                            select(QuarterResult.period_end).where(
                                QuarterResult.isin == isin, QuarterResult.basis == basis
                            )
                        )
                    )
                for f in recent:
                    if f["period_end"] in have:
                        continue
                    sleep(RESULTS_PAUSE_S)
                    data = c.get_bytes(f["xbrl"])
                    asked += 1
                    if not data:
                        continue
                    q = results.parse_xbrl(data.decode("utf-8", errors="replace"))
                    with session() as s:
                        upsert(
                            s,
                            QuarterResult,
                            [
                                {
                                    "isin": isin,
                                    "period_end": f["period_end"],
                                    "basis": basis,
                                    "eps": q["eps"],
                                    "profit_cr": q["profit_cr"],
                                    "revenue_cr": q["revenue_cr"],
                                    "xbrl_url": f["xbrl"][:300],
                                    "announced_at": announced.get(f["period_end"]),
                                }
                            ],
                            ["isin", "period_end", "basis"],
                        )
                    stored += 1
                with session() as s:
                    store_announced(s, isin, announced)
                with session() as s:
                    quarters = [
                        {
                            "period_end": r.period_end,
                            "eps": r.eps,
                            "profit_cr": r.profit_cr,
                            "revenue_cr": r.revenue_cr,
                        }
                        for r in s.scalars(
                            select(QuarterResult).where(
                                QuarterResult.isin == isin, QuarterResult.basis == basis
                            )
                        )
                    ]
                    ttm = results.trailing(quarters)
                    if ttm is None:
                        continue
                    close = s.scalar(
                        select(DailyBar.close)
                        .where(DailyBar.symbol == sym, DailyBar.close.is_not(None))
                        .order_by(DailyBar.date.desc())
                        .limit(1)
                    )
                    pe = (
                        round(close / ttm["eps"], 2)
                        if close and ttm["eps"] and ttm["eps"] > 0
                        else None
                    )
                    npm = (
                        round(ttm["profit_cr"] / ttm["revenue_cr"] * 100, 2)
                        if ttm["profit_cr"] is not None and ttm["revenue_cr"]
                        else None
                    )
                    upsert(
                        s,
                        Fundamental,
                        [
                            {
                                "isin": isin,
                                "as_of": today,
                                "basis": basis,
                                "eps": ttm["eps"],
                                "pe": pe,
                                "npm": npm,
                            }
                        ],
                        ["isin", "as_of"],
                    )
                    written += 1
            except Exception:  # one company's odd filing must not stop the rest
                log.warning("results for %s failed", sym, exc_info=True)
                failed.append(sym)
                if len(failed) >= 5 and not written:
                    raise RuntimeError(f"NSE results failing from the start: {failed}") from None
    return {
        "companies": len(held),
        "requests": asked,
        "quarters_stored": stored,
        "written": written,
        "failed": ",".join(failed),
    }


OPTIONS_PAUSE_S = 3.0
EXPECTED_MOVE_HORIZON_DAYS = 10
MIN_DAYS_TO_EXPIRY = 3


def collect_expected_moves(
    symbols: list[str] | None = None, sleep=time.sleep, horizon: int = EXPECTED_MOVE_HORIZON_DAYS
) -> dict:
    """What the options market expects around results, for holdings with options.

    By default only holdings with a results meeting in the next `horizon` days: two requests
    each (expiry dates, then that expiry's chain), so most evenings ask nothing. Agreed with
    Utsav on 22 Nov 2026. `symbols` runs it for named stocks instead, with no results date.
    """
    from financial_dashboard.portfolio import garch, options
    from financial_dashboard.read import calendar, home
    from financial_dashboard.read.portfolio import series_for

    today = today_ist()
    if symbols is None:
        isins, syms = home.held()
        meetings = calendar.upcoming(days=horizon, results_only=True, isins=isins, symbols=syms)[
            "meetings"
        ]
        targets = {m["symbol"]: date.fromisoformat(m["meeting_date"]) for m in meetings}
    else:
        targets = dict.fromkeys(symbols)
    done, skipped = [], {}
    first = True
    with NseClient() as c:
        for sym, results_on in targets.items():
            if not first:
                sleep(OPTIONS_PAUSE_S)
            first = False
            info = c.get_json("option_expiries", {"symbol": sym}) or {}
            expiries = sorted(
                d for d in (_parse_dmy_safe(x) for x in info.get("expiryDates") or []) if d
            )
            after = results_on or today + timedelta(days=MIN_DAYS_TO_EXPIRY)
            expiry = next(
                (d for d in expiries if d >= after and (d - today).days >= MIN_DAYS_TO_EXPIRY), None
            )
            if expiry is None:
                skipped[sym] = "no options" if not expiries else "no expiry after the results"
                continue
            sleep(OPTIONS_PAUSE_S)
            chain = (
                c.get_json(
                    "option_chain",
                    {"type": "Equity", "symbol": sym, "expiry": expiry.strftime("%d-%b-%Y")},
                )
                or {}
            )
            rec = chain.get("records") or {}
            spot = rec.get("underlyingValue")
            rows = [r for r in rec.get("data") or [] if r.get("CE") and r.get("PE")]
            if not spot or not rows:
                skipped[sym] = "empty chain"
                continue
            # the strike nearest the share price where both sides have a real quote and interest
            liquid = [
                r
                for r in rows
                if options.mid(r["CE"])
                and options.mid(r["PE"])
                and (r["CE"].get("openInterest") or 0) > 0
                and (r["PE"].get("openInterest") or 0) > 0
            ]
            if not liquid:
                skipped[sym] = "options too thinly traded"
                continue
            atm = min(liquid, key=lambda r: abs(r["strikePrice"] - spot))
            with session() as s:
                inst = s.scalar(select(Instrument).where(Instrument.nse_symbol == sym))
                if inst is None:
                    skipped[sym] = "unknown symbol"
                    continue
                fit = garch.from_prices(np.array(series_for(s, inst).values))
                m = options.expected_move(
                    spot,
                    atm["strikePrice"],
                    options.mid(atm["CE"]),
                    options.mid(atm["PE"]),
                    (expiry - today).days,
                    fit.now_pct if fit else None,
                )
                if m is None:
                    skipped[sym] = "no implied volatility"
                    continue
                upsert(
                    s,
                    ExpectedMoveRecord,
                    [
                        {
                            "isin": inst.isin,
                            "as_of": today,
                            "symbol": sym,
                            "results_date": results_on,
                            "expiry": expiry,
                            "spot": m.spot,
                            "strike": m.strike,
                            "straddle": m.straddle,
                            "days": m.days,
                            "iv_pct": m.iv_pct,
                            "move_pct": m.move_pct,
                            "move_rs": m.move_rs,
                            "event_move_pct": m.event_move_pct,
                            "normal_daily_pct": fit.now_pct if fit else None,
                        }
                    ],
                    ["isin", "as_of"],
                )
            done.append(sym)
    return {"asked": len(targets), "stored": ",".join(done), "skipped": skipped}


def _parse_dmy_safe(text: str) -> date | None:
    try:
        return datetime.strptime(text.strip(), "%d-%b-%Y").date()
    except (AttributeError, ValueError):
        return None


def collect_symbol_changes() -> dict:
    """NSE's ticker renames: one small file, so a renamed company keeps its whole price history."""
    data = symbols.fetch()
    if data is None:
        raise RuntimeError("NSE sent no symbol-change file")
    rows = symbols.parse(data)
    with session() as s:
        n = upsert(s, SymbolChange, rows, ["old_symbol", "changed_on"])
    return {"renames": len(rows), "upserted": n}


def store_announced(s, isin: str, announced: dict[date, datetime]) -> int:
    """Set the first-announced time on stored quarters that lack it."""
    n = 0
    for end, when in announced.items():
        n += s.execute(
            update(QuarterResult)
            .where(
                QuarterResult.isin == isin,
                QuarterResult.period_end == end,
                QuarterResult.announced_at.is_(None),
            )
            .values(announced_at=when)
        ).rowcount
    return n


def collect_corporate_actions(day: date | None = None) -> dict:
    return {"upserted": store_corporate_actions(events.fetch_corporate_actions(day or today_ist()))}


def store_corporate_actions(rows: list[dict]) -> int:
    recs = [
        {
            "symbol": r["symbol"],
            "isin": r["isin"],
            "company": (r["company"] or "")[:200],
            "series": r["series"],
            "subject": r["subject"][:300],
            "ex_date": date.fromisoformat(r["ex_date"]),
            "record_date": date.fromisoformat(r["record_date"]),
            "face_value": str(r["face_value"])[:10] if r.get("face_value") else None,
        }
        for r in rows
    ]
    with session() as s:
        return upsert(s, CorporateAction, recs, ["symbol", "ex_date", "subject"])


def collect_deals(day: date | None = None) -> dict:
    return {"upserted": store_deals(events.fetch_deals(day or today_ist()))}


def store_deals(rows: list[dict]) -> int:
    recs = [
        dict(r, date=date.fromisoformat(r["date"]), client_name=r["client_name"][:200])
        for r in rows
    ]
    with session() as s:
        return upsert(
            s,
            BulkBlockDeal,
            recs,
            ["deal_type", "date", "symbol", "client_name", "buy_sell", "qty", "price"],
        )


def collect_amfi(day: date | None = None) -> dict:
    day = day or today_ist()
    rows = amfi_nav.parse(amfi_nav.fetch(day))
    recs = [
        dict(
            r,
            date=date.fromisoformat(r["date"]),
            scheme_name=r["scheme_name"][:300],
            plan=(r["plan"] or "")[:80] or None,  # Postgres enforces lengths; SQLite never did
            option=(r["option"] or "")[:160] or None,
        )
        for r in rows
    ]
    with session() as s:
        n = upsert(s, MfNav, recs, ["scheme_code", "date"])
    return {"upserted": n}


def collect_rss() -> dict:
    items = rss.fetch_all()
    with session() as s:
        inst = s.execute(select(Instrument.isin, Instrument.name, Instrument.nse_symbol)).all()
    names = {rss.name_key(name): isin for isin, name, _ in inst if name}
    symbols = {sym: isin for isin, _, sym in inst if sym}
    items = rss.match(items, names, symbols)
    recs = [
        {
            "url": it["url"][:600],
            "source": it["source"],
            "title": it["title"][:500],
            "summary": it["summary"][:600],
            "published_at": datetime.fromisoformat(it["published_at"]),
            "matched_isin": it["matched_isin"],
            "matched_by": it["matched_by"],
        }
        for it in items
        if it["url"] and it["title"]
    ]
    with session() as s:
        n = upsert(s, NewsItem, recs, ["url"], update_cols=["matched_isin", "matched_by"])
    return {"upserted": n, "matched": sum(1 for it in items if it["matched_isin"])}


def collect_bars(symbols: list[str]) -> dict:
    """5m bars for the given NSE symbols (the day's stage-1 passes)."""
    total = 0
    for sym in sorted(set(symbols)):
        df = yf_bars.fetch_5m(sym)
        if df is None:
            continue
        recent = df.filter(pl.col("ts") >= (datetime.now(IST) - timedelta(days=10)))
        rows = [
            {
                "symbol": sym,
                "ts": r["ts"],
                "interval": "5m",
                "open": r["open"],
                "high": r["high"],
                "low": r["low"],
                "close": r["close"],
                "volume": r["volume"],
                "fetched_at": r["fetched_at"],
            }
            for r in recent.to_dicts()
        ]
        with session() as s:
            total += upsert(s, IntradayBar, rows, ["symbol", "ts", "interval"])
    return {"symbols": len(set(symbols)), "bars": total}
