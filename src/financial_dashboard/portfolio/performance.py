"""Portfolio performance arithmetic. Pure: no database, no clock.

Prices are made split-safe first. NSE's daily file carries PREV_CLOSE, which the exchange
adjusts on the ex-date of a split or bonus, so close / prev_close is the true daily return even
across a corporate action. Chaining those returns backwards from the last close gives a series
in today's share terms, which is what a holding entered with today's quantity needs.
Dividends are not added back.
"""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import date

from financial_dashboard.portfolio.holdings import Lot

# The EQ series cannot move more than 20% in a day, so a bigger jump is not a price move: it is
# a split, a bonus or a consolidation that the file failed to adjust for. MCX split 1:5 on
# 2 January 2026 and NSE still sent the pre-split PREV_CLOSE of 10,989 against a close of 2,216,
# which chained backwards turned a rising stock into one "67% below its high".
MAX_DAY_FACTOR = 1.3
# what such an event is normally worth: 1:2, 2:5, 1:3 ... and the same the other way for a
# consolidation, which is how the ratio is recovered when nobody tells us what happened
NICE_RATIOS = (1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 10.0, 20.0, 50.0, 100.0)
RATIO_TOLERANCE = 0.06


def adjusted_prev(prev_close: float, close: float) -> float:
    """Yesterday's price in today's share terms, when the file's own figure is pre-split.

    The ratio is read off the jump itself and snapped to a normal one. If nothing fits, the day
    is treated as flat: an unexplained gap is a worse answer than no move, because every rule
    downstream reads the series as a price history.
    """
    factor = close / prev_close
    if 1 / MAX_DAY_FACTOR <= factor <= MAX_DAY_FACTOR:
        return prev_close
    ratio = prev_close / close
    candidates = [*NICE_RATIOS, *(1 / r for r in NICE_RATIOS)]
    best = min(candidates, key=lambda r: abs(ratio / r - 1))
    return prev_close / best if abs(ratio / best - 1) <= RATIO_TOLERANCE else close


@dataclass(frozen=True)
class Bar:
    day: date
    close: float
    prev_close: float | None


class Series:
    """Adjusted closes of one instrument, with 'last known price on or before a day' lookups."""

    def __init__(self, bars: list[Bar]):
        bars = sorted((b for b in bars if b.close), key=lambda b: b.day)
        self.days = [b.day for b in bars]
        self.values: list[float] = [0.0] * len(bars)
        if not bars:
            return
        self.values[-1] = bars[-1].close
        for k in range(len(bars) - 1, 0, -1):
            prev = adjusted_prev(bars[k].prev_close or bars[k - 1].close, bars[k].close)
            self.values[k - 1] = self.values[k] * prev / bars[k].close

    def __bool__(self) -> bool:
        return bool(self.days)

    @property
    def first_day(self) -> date | None:
        return self.days[0] if self.days else None

    def at(self, day: date) -> float | None:
        """Price on `day`, or the last one before it: a stock that did not trade keeps its price."""
        i = bisect_right(self.days, day)
        return self.values[i - 1] if i else None

    def on_or_after(self, day: date) -> tuple[date, float] | None:
        i = bisect_left(self.days, day)
        return (self.days[i], self.values[i]) if i < len(self.days) else None


def value_history(days: list[date], lots: list[Lot], series: dict[str, Series]) -> list[dict]:
    """Per day: what the lots held that day were worth, and what had been paid for them.

    A lot with no buy date is treated as held for the whole window. A lot is left out of a day,
    on both sides, when it was not bought yet or its company has no price by then.
    """
    out = []
    for day in days:
        value = invested = 0.0
        for lot in lots:
            if lot.buy_date and lot.buy_date > day:
                continue
            s = series.get(lot.isin)
            px = s.at(day) if s else None
            if px is None:
                continue
            value += lot.qty * px
            invested += lot.qty * lot.buy_price
        if invested:
            out.append(
                {"date": day.isoformat(), "value": round(value, 2), "invested": round(invested, 2)}
            )
    return out


def basket_return(lots: list[Lot], series: dict[str, Series], start: date, end: date) -> dict:
    """How today's holdings, as one basket, moved between two days. % and coverage."""
    then = now = 0.0
    covered = 0
    for lot in lots:
        s = series.get(lot.isin)
        a, b = (s.at(start), s.at(end)) if s else (None, None)
        if a is None or b is None:
            continue
        then += lot.qty * a
        now += lot.qty * b
        covered += 1
    return {
        "pct": round((now / then - 1) * 100, 2) if then else None,
        "lots_covered": covered,
        "lots_total": len(lots),
    }


def against_benchmark(lots: list[Lot], series: dict[str, Series], bench: Series, end: date) -> dict:
    """The same rupees put into the benchmark on the same dates, against what the stocks did.

    Only lots with a buy date inside the benchmark's history can be compared; the rest are
    counted in `lots_skipped` so the page can say so.
    """
    invested = stocks = bench_value = 0.0
    covered = 0
    bench_now = bench.at(end) if bench else None
    for lot in lots:
        s = series.get(lot.isin)
        now = s.at(end) if s else None
        if now is None or bench_now is None or lot.buy_date is None:
            continue
        if bench.first_day is None or lot.buy_date < bench.first_day:
            continue
        entry = bench.on_or_after(lot.buy_date)
        if entry is None:
            continue
        cost = lot.qty * lot.buy_price
        invested += cost
        stocks += lot.qty * now
        bench_value += cost / entry[1] * bench_now
        covered += 1

    def pct(v: float) -> float | None:
        return round((v / invested - 1) * 100, 2) if invested else None

    return {
        "invested": round(invested, 2),
        "stocks_value": round(stocks, 2),
        "benchmark_value": round(bench_value, 2),
        "stocks_pct": pct(stocks),
        "benchmark_pct": pct(bench_value),
        "ahead_by": round(stocks - bench_value, 2) if invested else None,
        "lots_covered": covered,
        "lots_skipped": len(lots) - covered,
    }
