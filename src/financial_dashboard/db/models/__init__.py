"""All ORM models. Import this module so Alembic and the session see every table."""

from financial_dashboard.db.models.base import Base
from financial_dashboard.db.models.filings import (
    Announcement,
    AnnouncementExtract,
    AnnouncementScore,
    EventOutcome,
    JobRun,
)
from financial_dashboard.db.models.ipo import IpoApplication, IpoIssue
from financial_dashboard.db.models.market import (
    BoardMeeting,
    BseDailyBar,
    BulkBlockDeal,
    CorporateAction,
    DailyBar,
    Fundamental,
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
from financial_dashboard.db.models.portfolio import Holding, Sale

__all__ = [
    "Announcement",
    "AnnouncementExtract",
    "AnnouncementScore",
    "Base",
    "BoardMeeting",
    "BseDailyBar",
    "BulkBlockDeal",
    "CorporateAction",
    "SymbolChange",
    "IndexClose",
    "QuarterResult",
    "DailyBar",
    "EventOutcome",
    "Fundamental",
    "Holding",
    "IpoApplication",
    "IpoIssue",
    "Sale",
    "Holiday",
    "IndexMember",
    "Instrument",
    "IntradayBar",
    "MarketFlow",
    "JobRun",
    "MfNav",
    "NewsItem",
    "Shareholding",
]
