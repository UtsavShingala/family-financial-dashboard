"""Instruments, prices, events, news, NAVs."""

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from financial_dashboard.db.models.base import Base, IngestedMixin


class Instrument(Base, IngestedMixin):
    """One row per ISIN. BSE code and NSE symbol both hang off it."""

    __tablename__ = "instrument"

    isin: Mapped[str] = mapped_column(String(12), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    bse_scrip_cd: Mapped[str | None] = mapped_column(String(10), unique=True, index=True)
    bse_symbol: Mapped[str | None] = mapped_column(String(20), index=True)
    bse_status: Mapped[str | None] = mapped_column(String(12))  # Active | Suspended
    nse_symbol: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    bse_group: Mapped[str | None] = mapped_column(String(4))
    is_sme: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_illiquid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    industry: Mapped[str | None] = mapped_column(String(120))
    mcap_cr: Mapped[float | None] = mapped_column(Float)
    mcap_as_of: Mapped[date | None] = mapped_column(Date)


class DailyBar(Base, IngestedMixin):
    """From NSE sec_bhavdata_full. vwap = AVG_PRICE."""

    __tablename__ = "daily_bar"
    __table_args__ = (Index("ix_daily_bar_date", "date"),)  # the key starts with the symbol

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    series: Mapped[str] = mapped_column(String(3), nullable=False)
    isin: Mapped[str | None] = mapped_column(String(12), index=True)
    prev_close: Mapped[float | None] = mapped_column(Float)
    open: Mapped[float | None] = mapped_column(Float)
    high: Mapped[float | None] = mapped_column(Float)
    low: Mapped[float | None] = mapped_column(Float)
    last: Mapped[float | None] = mapped_column(Float)
    close: Mapped[float | None] = mapped_column(Float)
    vwap: Mapped[float | None] = mapped_column(Float)
    volume: Mapped[float | None] = mapped_column(Float)
    turnover_lacs: Mapped[float | None] = mapped_column(Float)
    trades: Mapped[float | None] = mapped_column(Float)
    deliv_qty: Mapped[float | None] = mapped_column(Float)
    deliv_pct: Mapped[float | None] = mapped_column(Float)


class BseDailyBar(Base, IngestedMixin):
    """Closing prices from BSE's UDiFF bhavcopy, for companies NSE does not list.

    Kept apart from daily_bar rather than mixed into it: that table is keyed by NSE symbol, and
    the same ticker can mean a different company on the two exchanges.
    """

    __tablename__ = "bse_daily_bar"

    scrip_cd: Mapped[str] = mapped_column(String(10), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    isin: Mapped[str | None] = mapped_column(String(12), index=True)
    symbol: Mapped[str | None] = mapped_column(String(20), index=True)
    series: Mapped[str | None] = mapped_column(String(3))
    open: Mapped[float | None] = mapped_column(Float)
    high: Mapped[float | None] = mapped_column(Float)
    low: Mapped[float | None] = mapped_column(Float)
    close: Mapped[float | None] = mapped_column(Float)
    last: Mapped[float | None] = mapped_column(Float)
    prev_close: Mapped[float | None] = mapped_column(Float)
    volume: Mapped[float | None] = mapped_column(Float)
    turnover: Mapped[float | None] = mapped_column(Float)
    trades: Mapped[float | None] = mapped_column(Float)


class IntradayBar(Base):
    __tablename__ = "intraday_bar"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    interval: Mapped[str] = mapped_column(String(4), primary_key=True, default="5m")
    open: Mapped[float | None] = mapped_column(Float)
    high: Mapped[float | None] = mapped_column(Float)
    low: Mapped[float | None] = mapped_column(Float)
    close: Mapped[float | None] = mapped_column(Float)
    volume: Mapped[float | None] = mapped_column(Float)
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Fundamental(Base, IngestedMixin):
    """What a company earns and what the market pays for it, one row per company per day.

    Kept as a series rather than a single current row: a P/E means little on its own, and next
    year the useful question will be whether this one is high or low for this company.
    """

    __tablename__ = "fundamental"

    isin: Mapped[str] = mapped_column(String(12), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, primary_key=True)
    basis: Mapped[str | None] = mapped_column(String(12))  # consolidated | standalone
    eps: Mapped[float | None] = mapped_column(Float)
    pe: Mapped[float | None] = mapped_column(Float)
    pb: Mapped[float | None] = mapped_column(Float)
    roe: Mapped[float | None] = mapped_column(Float)
    opm: Mapped[float | None] = mapped_column(Float)
    npm: Mapped[float | None] = mapped_column(Float)
    face_value: Mapped[float | None] = mapped_column(Float)
    mcap_cr: Mapped[float | None] = mapped_column(Float)
    mcap_ff_cr: Mapped[float | None] = mapped_column(Float)
    bse_sector: Mapped[str | None] = mapped_column(String(60))
    bse_industry: Mapped[str | None] = mapped_column(String(60))


class MarketFlow(Base, IngestedMixin):
    """FII and DII buying and selling across the whole market, one row per day per category."""

    __tablename__ = "market_flow"

    date: Mapped[date] = mapped_column(Date, primary_key=True)
    category: Mapped[str] = mapped_column(String(4), primary_key=True)  # FII | DII
    buy_cr: Mapped[float | None] = mapped_column(Float)
    sell_cr: Mapped[float | None] = mapped_column(Float)
    net_cr: Mapped[float | None] = mapped_column(Float)


class Shareholding(Base, IngestedMixin):
    """Who owns the company, at each quarter end. The direction is the useful part."""

    __tablename__ = "shareholding"

    isin: Mapped[str] = mapped_column(String(12), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, primary_key=True)
    promoter_pct: Mapped[float | None] = mapped_column(Float)
    public_pct: Mapped[float | None] = mapped_column(Float)
    trusts_pct: Mapped[float | None] = mapped_column(Float)


class IndexMember(Base, IngestedMixin):
    """Which companies are in which NSE index, as of the last collection.

    Rewritten whole on every run: a company that leaves the Nifty 50 must disappear from it, and
    the lists are small enough that replacing them is simpler than working out the difference.
    """

    __tablename__ = "index_member"

    index_key: Mapped[str] = mapped_column(String(20), primary_key=True)
    isin: Mapped[str] = mapped_column(String(12), primary_key=True)
    symbol: Mapped[str | None] = mapped_column(String(20), index=True)
    as_of: Mapped[date | None] = mapped_column(Date)


class Holiday(Base):
    __tablename__ = "holiday"

    date: Mapped[date] = mapped_column(Date, primary_key=True)
    description: Mapped[str] = mapped_column(String(200), default="")


class BoardMeeting(Base, IngestedMixin):
    __tablename__ = "board_meeting"
    __table_args__ = (UniqueConstraint("symbol", "meeting_date", "purpose", name="uq_bm"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    isin: Mapped[str | None] = mapped_column(String(12), index=True)
    company: Mapped[str | None] = mapped_column(String(200))
    meeting_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    purpose: Mapped[str | None] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(String(2000))
    intimated_at: Mapped[str | None] = mapped_column(String(40))
    attachment: Mapped[str | None] = mapped_column(String(400))


class CorporateAction(Base, IngestedMixin):
    __tablename__ = "corporate_action"
    __table_args__ = (UniqueConstraint("symbol", "ex_date", "subject", name="uq_ca"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    isin: Mapped[str | None] = mapped_column(String(12), index=True)
    company: Mapped[str | None] = mapped_column(String(200))
    series: Mapped[str | None] = mapped_column(String(3))
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    ex_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    record_date: Mapped[date | None] = mapped_column(Date)
    face_value: Mapped[str | None] = mapped_column(String(10))


class BulkBlockDeal(Base, IngestedMixin):
    __tablename__ = "bulk_block_deal"
    __table_args__ = (
        UniqueConstraint(
            "deal_type", "date", "symbol", "client_name", "buy_sell", "qty", "price", name="uq_deal"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    deal_type: Mapped[str] = mapped_column(String(5), nullable=False)
    date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    symbol: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    client_name: Mapped[str] = mapped_column(String(200), nullable=False)
    buy_sell: Mapped[str] = mapped_column(String(4), nullable=False)
    qty: Mapped[float] = mapped_column(Float, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    remarks: Mapped[str | None] = mapped_column(String(200))


class NewsItem(Base, IngestedMixin):
    __tablename__ = "news_item"
    __table_args__ = (Index("ix_news_matched", "matched_isin", "published_at"),)

    url: Mapped[str] = mapped_column(String(600), primary_key=True)
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[str | None] = mapped_column(String(600))
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    matched_isin: Mapped[str | None] = mapped_column(String(12))
    matched_by: Mapped[str | None] = mapped_column(String(10))


class MfNav(Base, IngestedMixin):
    __tablename__ = "mf_nav"

    scheme_code: Mapped[str] = mapped_column(String(10), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    scheme_name: Mapped[str] = mapped_column(String(300), nullable=False)
    isin_growth: Mapped[str | None] = mapped_column(String(12), index=True)
    isin_reinvest: Mapped[str | None] = mapped_column(String(12))
    # AMFI option names run long ("Monthly - Reinvestment & Payout of Income Distribution cum
    # Capital Withdrawal Option" is 84 characters); SQLite never enforced the old limit of 40
    plan: Mapped[str | None] = mapped_column(String(80))
    option: Mapped[str | None] = mapped_column(String(160))
    nav: Mapped[float] = mapped_column(Float, nullable=False)


# JSON kept generic so the same models run on SQLite now and Postgres later
RawJSON = JSON


class SymbolChange(Base, IngestedMixin):
    """An NSE ticker rename, from symbolchange.csv: price history under `old_symbol` before
    `changed_on` belongs to the company that trades as `new_symbol` from then on."""

    __tablename__ = "symbol_change"

    old_symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    changed_on: Mapped[date] = mapped_column(Date, primary_key=True)
    new_symbol: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    company: Mapped[str | None] = mapped_column(String(200))


class IndexClose(Base, IngestedMixin):
    """One NSE index on one day, from ind_close_all: the close and the index's own valuation."""

    __tablename__ = "index_close"

    index_name: Mapped[str] = mapped_column(String(80), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    open: Mapped[float | None] = mapped_column(Float)
    high: Mapped[float | None] = mapped_column(Float)
    low: Mapped[float | None] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    turnover_cr: Mapped[float | None] = mapped_column(Float)
    pe: Mapped[float | None] = mapped_column(Float)
    pb: Mapped[float | None] = mapped_column(Float)
    div_yield: Mapped[float | None] = mapped_column(Float)


class QuarterResult(Base, IngestedMixin):
    """One quarter's reported figures, read once from its XBRL on NSE and kept, so a quarterly
    refresh only fetches quarters it has not seen."""

    __tablename__ = "quarter_result"

    isin: Mapped[str] = mapped_column(String(12), primary_key=True)
    period_end: Mapped[date] = mapped_column(Date, primary_key=True)
    basis: Mapped[str] = mapped_column(String(12), primary_key=True)  # consolidated | standalone
    eps: Mapped[float | None] = mapped_column(Float)
    profit_cr: Mapped[float | None] = mapped_column(Float)
    revenue_cr: Mapped[float | None] = mapped_column(Float)
    xbrl_url: Mapped[str | None] = mapped_column(String(300))
    # when the results first reached the exchange (earliest filing of the quarter, either basis):
    # the day the price could first react to them
    announced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReplayRun(Base):
    """One replay of the portfolio rules on history: the code it ran, its settings, its numbers.
    Kept whole per run, so every hit rate on a page traces back to the exact rules behind it."""

    __tablename__ = "replay_run"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    ran_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    code_version: Mapped[str | None] = mapped_column(String(40))
    params: Mapped[dict] = mapped_column(JSON, nullable=False)
    results: Mapped[list] = mapped_column(JSON, nullable=False)


class ForecastRun(Base):
    """One run of the Forecast lab: the code, the design, and every model's scores."""

    __tablename__ = "forecast_run"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    ran_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    code_version: Mapped[str | None] = mapped_column(String(40))
    params: Mapped[dict] = mapped_column(JSON, nullable=False)
    results: Mapped[dict] = mapped_column(JSON, nullable=False)


class ExpectedMoveRecord(Base, IngestedMixin):
    """What the options market priced for one stock on one day: the at-the-money straddle,
    its Black-Scholes implied volatility, the move it implies to expiry, and the part of it
    priced for the results day alone."""

    __tablename__ = "expected_move"

    isin: Mapped[str] = mapped_column(String(12), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    results_date: Mapped[date | None] = mapped_column(Date)
    expiry: Mapped[date] = mapped_column(Date, nullable=False)
    spot: Mapped[float] = mapped_column(Float, nullable=False)
    strike: Mapped[float] = mapped_column(Float, nullable=False)
    straddle: Mapped[float] = mapped_column(Float, nullable=False)
    days: Mapped[int] = mapped_column(nullable=False)
    iv_pct: Mapped[float] = mapped_column(Float, nullable=False)
    move_pct: Mapped[float] = mapped_column(Float, nullable=False)
    move_rs: Mapped[float] = mapped_column(Float, nullable=False)
    event_move_pct: Mapped[float | None] = mapped_column(Float)
    normal_daily_pct: Mapped[float | None] = mapped_column(Float)
