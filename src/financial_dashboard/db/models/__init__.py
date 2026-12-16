"""All ORM models. Import this module so Alembic and the session see every table."""

from financial_dashboard.db.models.base import Base
from financial_dashboard.db.models.filings import (
    Announcement,
    AnnouncementExtract,
    AnnouncementScore,
    EventOutcome,
    JobRun,
)
from financial_dashboard.db.models.market import (
    BoardMeeting,
    BseDailyBar,
    BulkBlockDeal,
    CorporateAction,
    DailyBar,
    ExpectedMoveRecord,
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
    ReplayRun,
    Shareholding,
    SymbolChange,
)
from financial_dashboard.db.models.portfolio import Holding, Sale
from financial_dashboard.db.models.search import Passage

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
    "ReplayRun",
    "ExpectedMoveRecord",
    "DailyBar",
    "EventOutcome",
    "Fundamental",
    "Holding",
    "Sale",
    "Holiday",
    "IndexMember",
    "Instrument",
    "IntradayBar",
    "MarketFlow",
    "JobRun",
    "MfNav",
    "NewsItem",
    "Passage",
    "Shareholding",
]
