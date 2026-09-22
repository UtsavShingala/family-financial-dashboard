"""Health check for one holding: plain observations, each from one rule. Pure.

An observation states a fact with its numbers. It is not advice and carries no probability. A rule
that lacks the history it needs stays silent instead of guessing, so a young price history gives
fewer observations, not wrong ones.

tone:  "caution" = worth a closer look · "good" = a supportive fact · "info" = context
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import mean, pstdev

from financial_dashboard.portfolio.performance import Series

# thresholds in one place so they can be tuned, and later tested against history
LONG_AVG, SHORT_AVG = 200, 50
NEAR_AVG_PCT = 2.0
FAR_FROM_HIGH_PCT = 25.0
NEAR_HIGH_PCT = 5.0
BIG_LOSS_PCT, BIG_GAIN_PCT = -20.0, 50.0
HEAVY_WEIGHT_PCT, VERY_HEAVY_WEIGHT_PCT = 25.0, 40.0
LAG_INDEX_PCT = 10.0
CHOPPY_DAILY_MOVE_PCT = 3.0
RESULTS_SOON_DAYS = 10
# Valuation and profitability. A P/E only means something next to something else, so the first
# comparison is with the company's own industry and the absolute lines are the fallback.
DEAR_VS_INDUSTRY = 1.6  # times the industry's middle P/E
CHEAP_VS_INDUSTRY = 0.6
DEAR_PE = 60.0  # when there is nothing to compare with
INDUSTRY_MIN_COMPANIES = 5
WEAK_ROE_PCT, STRONG_ROE_PCT = 8.0, 18.0
# promoters buying or selling their own company, quarter on quarter, in points
PROMOTER_MOVE_PCT = 2.0


@dataclass(frozen=True)
class Observation:
    code: str
    tone: str  # caution | good | info
    text: str


@dataclass
class HoldingFacts:
    """Everything the rules may look at for one company. Optional parts default to 'unknown'."""

    series: Series
    today: date
    pnl_pct: float | None = None
    weight_pct: float | None = None
    is_sme: bool = False
    is_illiquid: bool = False
    bench: Series | None = None
    results_in_days: int | None = None
    recent_filings: list[dict] = field(default_factory=list)  # {label, days_ago, tier}
    recent_deals: list[dict] = field(default_factory=list)  # {client, side, value_cr, days_ago}
    # what the company earns and what the market pays for it (BSE); None where BSE has no figure
    eps: float | None = None
    pe: float | None = None
    roe: float | None = None
    industry: str | None = None
    industry_pe: float | None = None  # the middle P/E of its industry
    industry_n: int = 0
    # who owns it, from the quarterly filing
    promoter_pct: float | None = None
    promoter_prev_pct: float | None = None
    promoter_quarter: str | None = None


def _avg(values: list[float], n: int) -> float | None:
    return mean(values[-n:]) if len(values) >= n else None


def _pct(a: float, b: float) -> float:
    return (a / b - 1) * 100


def trend(f: HoldingFacts) -> list[Observation]:
    v = f.series.values
    if not v:
        return []
    out = []
    last = v[-1]
    long_avg, short_avg = _avg(v, LONG_AVG), _avg(v, SHORT_AVG)
    if long_avg:
        gap = _pct(last, long_avg)
        if gap < -NEAR_AVG_PCT:
            out.append(
                Observation(
                    "below_long_avg",
                    "caution",
                    f"Price is {abs(gap):.0f}% below its {LONG_AVG}-day average: "
                    "the long trend is down.",
                )
            )
        elif gap > NEAR_AVG_PCT:
            out.append(
                Observation(
                    "above_long_avg",
                    "good",
                    f"Price is {gap:.0f}% above its {LONG_AVG}-day average: the long trend is up.",
                )
            )
    if short_avg and long_avg:
        if short_avg < long_avg and last < short_avg:
            out.append(
                Observation(
                    "weak_both_avgs",
                    "caution",
                    f"Below both its {SHORT_AVG}-day and {LONG_AVG}-day averages, "
                    "and the shorter one is under the longer one.",
                )
            )
    elif short_avg:
        gap = _pct(last, short_avg)
        if abs(gap) > NEAR_AVG_PCT:
            out.append(
                Observation(
                    "vs_short_avg",
                    "caution" if gap < 0 else "good",
                    f"Price is {abs(gap):.0f}% {'below' if gap < 0 else 'above'} "
                    f"its {SHORT_AVG}-day average.",
                )
            )
    return out


def distance_from_high(f: HoldingFacts) -> list[Observation]:
    v = f.series.values
    if len(v) < SHORT_AVG:
        return []
    window = v[-250:]
    high = max(window)
    gap = _pct(v[-1], high)
    span = f"the last {len(window)} sessions"
    if gap <= -FAR_FROM_HIGH_PCT:
        return [
            Observation("far_from_high", "caution", f"{abs(gap):.0f}% below its high of {span}.")
        ]
    if gap >= -NEAR_HIGH_PCT:
        return [Observation("near_high", "good", f"Within {abs(gap):.0f}% of its high of {span}.")]
    return []


def against_index(f: HoldingFacts) -> list[Observation]:
    if not f.bench or not f.series:
        return []
    start = f.today - timedelta(days=91)
    a0, a1 = f.series.at(start), f.series.at(f.today)
    b0, b1 = f.bench.at(start), f.bench.at(f.today)
    if not (a0 and a1 and b0 and b1):
        return []
    # rounded first, so the three numbers in the sentence always add up
    stock, index = round(_pct(a1, a0)), round(_pct(b1, b0))
    diff = stock - index
    if abs(diff) < LAG_INDEX_PCT:
        return []
    how = "behind" if diff < 0 else "ahead of"
    return [
        Observation(
            "lags_index" if diff < 0 else "beats_index",
            "caution" if diff < 0 else "good",
            f"Over 3 months it moved {stock:+.0f}% against {index:+.0f}% for the Nifty fund: "
            f"{abs(diff):.0f} points {how} the market.",
        )
    ]


def choppiness(f: HoldingFacts) -> list[Observation]:
    v = f.series.values[-61:]
    if len(v) < 21:
        return []
    moves = [_pct(b, a) for a, b in zip(v, v[1:], strict=False)]
    typical = pstdev(moves)
    if typical < CHOPPY_DAILY_MOVE_PCT:
        return []
    return [
        Observation(
            "choppy",
            "info",
            f"Swings a lot: a typical day moves it about {typical:.1f}%, up or down.",
        )
    ]


def your_position(f: HoldingFacts) -> list[Observation]:
    out = []
    if f.pnl_pct is not None and f.pnl_pct <= BIG_LOSS_PCT:
        out.append(
            Observation(
                "big_loss",
                "caution",
                f"You are down {abs(f.pnl_pct):.0f}% on what you paid. It needs "
                f"{(100 / (100 + f.pnl_pct) - 1) * 100:.0f}% from here just to get back to even.",
            )
        )
    elif f.pnl_pct is not None and f.pnl_pct >= BIG_GAIN_PCT:
        out.append(
            Observation("big_gain", "info", f"You are up {f.pnl_pct:.0f}% on what you paid.")
        )
    if f.weight_pct is not None and f.weight_pct >= HEAVY_WEIGHT_PCT:
        very = f.weight_pct >= VERY_HEAVY_WEIGHT_PCT
        out.append(
            Observation(
                "very_heavy_weight" if very else "heavy_weight",
                "caution",
                f"This one stock is {f.weight_pct:.0f}% of the portfolio"
                + (": a bad quarter here hurts everything." if very else "."),
            )
        )
    return out


def liquidity(f: HoldingFacts) -> list[Observation]:
    if f.is_sme:
        return [
            Observation(
                "sme",
                "caution",
                "Listed on the SME platform: it trades in fixed lots and can be hard to sell.",
            )
        ]
    if f.is_illiquid:
        return [
            Observation(
                "illiquid",
                "caution",
                "Thinly traded: selling at the quoted price may not be possible.",
            )
        ]
    return []


def coming_up(f: HoldingFacts) -> list[Observation]:
    d = f.results_in_days
    if d is None or d < 0 or d > RESULTS_SOON_DAYS:
        return []
    when = "today" if d == 0 else "tomorrow" if d == 1 else f"in {d} days"
    return [
        Observation(
            "results_soon", "info", f"Results are due {when}. Prices often jump either way."
        )
    ]


def recent_news(f: HoldingFacts) -> list[Observation]:
    out = []
    for x in f.recent_filings[:2]:
        ago = "today" if x["days_ago"] == 0 else f"{x['days_ago']} days ago"
        out.append(Observation("recent_filing", "info", f"Filed {ago}: {x['label']}."))
    for d in f.recent_deals[:2]:
        side = "bought" if d["side"] == "B" else "sold"
        out.append(
            Observation(
                "deal_buy" if d["side"] == "B" else "deal_sell",
                "info",
                f"{d['client']} {side} ₹{d['value_cr']:.1f} cr in a large deal "
                f"{d['days_ago']} days ago.",
            )
        )
    return out


def ownership(f: HoldingFacts) -> list[Observation]:
    """What the people who run the company did with their own shares.

    Promoters know the business better than any outside rule does, so a stake they cut is worth
    a look and a stake they add is worth noting. Only the change between two filed quarters is
    read; the level on its own says little, since plenty of good companies are widely held.
    """
    if f.promoter_pct is None or f.promoter_prev_pct is None:
        return []
    move = f.promoter_pct - f.promoter_prev_pct
    when = f" in the quarter to {f.promoter_quarter}" if f.promoter_quarter else ""
    if move <= -PROMOTER_MOVE_PCT:
        return [
            Observation(
                "promoters_selling",
                "caution",
                f"The promoters cut their own stake from {f.promoter_prev_pct:.1f}% to "
                f"{f.promoter_pct:.1f}%{when}.",
            )
        ]
    if move >= PROMOTER_MOVE_PCT:
        return [
            Observation(
                "promoters_buying",
                "good",
                f"The promoters raised their own stake from {f.promoter_prev_pct:.1f}% to "
                f"{f.promoter_pct:.1f}%{when}.",
            )
        ]
    return []


def business(f: HoldingFacts) -> list[Observation]:
    """What the company earns, and what the market is paying for it.

    Everything else in this file reads the price; this rule is the only one that looks at the
    business. The numbers are BSE's own, on a trailing twelve months, so they say what has
    happened, not what will.
    """
    out = []
    if f.eps is not None and f.eps <= 0:
        out.append(
            Observation(
                "loss_making",
                "caution",
                f"It is not making a profit: {abs(f.eps):.2f} rupees of loss per share over the "
                "last twelve months.",
            )
        )
    elif f.pe and f.pe > 0:
        comparable = f.industry_pe and f.industry_n >= INDUSTRY_MIN_COMPANIES
        if comparable and f.pe >= f.industry_pe * DEAR_VS_INDUSTRY:
            out.append(
                Observation(
                    "dear_vs_industry",
                    "caution",
                    f"At {f.pe:.0f} times earnings it is dearer than most of {f.industry}, where "
                    f"the middle company is on {f.industry_pe:.0f} ({f.industry_n} companies).",
                )
            )
        elif comparable and f.pe <= f.industry_pe * CHEAP_VS_INDUSTRY:
            out.append(
                Observation(
                    "cheap_vs_industry",
                    "good",
                    f"At {f.pe:.0f} times earnings it is cheaper than most of {f.industry}, where "
                    f"the middle company is on {f.industry_pe:.0f}.",
                )
            )
        elif not comparable and f.pe >= DEAR_PE:
            out.append(
                Observation(
                    "dear_price",
                    "caution",
                    f"{f.pe:.0f} times its earnings: a lot of growth is already in the price.",
                )
            )

    if f.roe is not None and (f.eps or 0) > 0:
        if f.roe < WEAK_ROE_PCT:
            out.append(
                Observation(
                    "weak_returns",
                    "caution",
                    f"It earns {f.roe:.0f}% a year on shareholders' money, which a fixed deposit "
                    "roughly matches.",
                )
            )
        elif f.roe >= STRONG_ROE_PCT:
            out.append(
                Observation(
                    "strong_returns",
                    "good",
                    f"It earns {f.roe:.0f}% a year on shareholders' money.",
                )
            )
    return out


RULES = (
    your_position,
    business,
    ownership,
    trend,
    distance_from_high,
    against_index,
    liquidity,
    coming_up,
    recent_news,
    choppiness,
)
TONE_ORDER = {"caution": 0, "good": 1, "info": 2}


def check(f: HoldingFacts) -> list[Observation]:
    """Every observation that applies, cautions first. Stable within a tone."""
    found = [o for rule in RULES for o in rule(f)]
    return sorted(found, key=lambda o: TONE_ORDER[o.tone])
