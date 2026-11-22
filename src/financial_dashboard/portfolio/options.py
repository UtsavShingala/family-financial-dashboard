"""What the options market expects a stock to move by, from Black-Scholes. Pure.

The at-the-money straddle (a call and a put at the strike nearest the share price) costs about
what the market expects the stock to move by expiry, in either direction. Its implied
volatility, the sigma that makes Black-Scholes give that price, turns into an expected move:
share price x sigma x sqrt(years to expiry), about one standard deviation, so roughly two
times in three the stock ends inside it.

Around results, part of that variance belongs to the results day itself. Taking away the
stock's normal daily variance (from its GARCH fit) for the other days leaves the move priced
for the results day alone:
    results-day variance = sigma^2 * T - normal_daily^2 * (days - 1)
A negative answer means the options price no extra move for the results.
"""

import math
from dataclasses import dataclass

RISK_FREE = 0.065  # about the Indian 91-day T-bill yield; it changes the answer very little
DAYS_A_YEAR = 365
TRADING_DAYS_A_YEAR = 250


def _cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs_price(
    spot: float, strike: float, years: float, sigma: float, call: bool, r: float = RISK_FREE
) -> float:
    if years <= 0 or sigma <= 0:
        return max(0.0, (spot - strike) if call else (strike - spot))
    d1 = (math.log(spot / strike) + (r + sigma * sigma / 2) * years) / (sigma * math.sqrt(years))
    d2 = d1 - sigma * math.sqrt(years)
    if call:
        return spot * _cdf(d1) - strike * math.exp(-r * years) * _cdf(d2)
    return strike * math.exp(-r * years) * _cdf(-d2) - spot * _cdf(-d1)


def straddle_iv(
    spot: float, strike: float, years: float, price: float, r: float = RISK_FREE
) -> float | None:
    """The sigma at which a call plus a put at `strike` cost `price`. Bisection: the straddle
    price only rises with sigma, so it cannot miss."""
    if price <= 0 or years <= 0:
        return None

    def cost(s: float) -> float:
        return bs_price(spot, strike, years, s, True, r) + bs_price(
            spot, strike, years, s, False, r
        )

    lo, hi = 1e-4, 5.0
    if cost(hi) < price or cost(lo) > price:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if cost(mid) < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


@dataclass(frozen=True)
class ExpectedMove:
    spot: float
    strike: float
    straddle: float
    days: int
    iv_pct: float  # annualised implied volatility, %
    move_pct: float  # about one standard deviation to expiry, %
    move_rs: float
    event_move_pct: float | None  # the part priced for the results day alone, %


def expected_move(
    spot: float,
    strike: float,
    call_mid: float,
    put_mid: float,
    days: int,
    normal_daily_pct: float | None,
) -> ExpectedMove | None:
    """`days`: calendar days to expiry (at least 1); `normal_daily_pct`: the GARCH daily move."""
    days = max(days, 1)
    years = days / DAYS_A_YEAR
    price = call_mid + put_mid
    iv = straddle_iv(spot, strike, years, price)
    if iv is None:
        return None
    move = iv * math.sqrt(years)
    event = None
    if normal_daily_pct is not None:
        trading = max(1, round(days * TRADING_DAYS_A_YEAR / DAYS_A_YEAR))
        rest = (normal_daily_pct / 100) ** 2 * (trading - 1)
        left = move * move - rest
        event = round(math.sqrt(left) * 100, 2) if left > 0 else 0.0
    return ExpectedMove(
        spot=spot,
        strike=strike,
        straddle=round(price, 2),
        days=days,
        iv_pct=round(iv * 100, 1),
        move_pct=round(move * 100, 2),
        move_rs=round(spot * move, 2),
        event_move_pct=event,
    )


def mid(quote: dict) -> float | None:
    """Mid of bid and ask when both exist, else the last trade; None when nothing traded."""
    bid, ask, last = (
        quote.get("buyPrice1") or 0,
        quote.get("sellPrice1") or 0,
        quote.get("lastPrice") or 0,
    )
    if bid > 0 and ask > 0 and ask >= bid:
        return (bid + ask) / 2
    return last if last > 0 else None
