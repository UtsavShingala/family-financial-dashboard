"""Sales, dividends and XIRR. Pure: no database, no clock.

Sales are matched against purchases of the same company and owner, oldest first (FIFO, the
order Indian tax rules use for listed shares). A purchase with no buy date counts as the oldest,
since it was usually bought before anything that has a date. What is left after matching is
what is still held; every page that counts shares uses that.

Dividends are counted for the shares held on each ex-date: a dividend paid before a split was paid
on the old, smaller number of shares. A purchase with no date is taken as held all along, and how
much of the total rests on that is kept apart so the page can say it. Only dividends with an
ex-date in our records count, so the total starts when the corporate-actions history does.
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date

from financial_dashboard.normalise.dividends import dividend_per_share
from financial_dashboard.portfolio.holdings import Lot

OLDEST = date.min


@dataclass(frozen=True)
class Sale:
    id: int
    isin: str
    qty: float
    price: float
    sold_on: date
    owner: str | None = None
    note: str | None = None


@dataclass(frozen=True)
class Matched:
    """The part of one purchase that one sale used up."""

    sale_id: int
    lot_id: int
    qty: float
    buy_price: float
    sell_price: float
    buy_date: date | None
    sold_on: date

    @property
    def profit(self) -> float:
        return self.qty * (self.sell_price - self.buy_price)


class LedgerError(ValueError):
    """Sales that the purchases cannot cover."""


def _key(x: Lot | Sale) -> tuple[str, str | None]:
    return x.isin, x.owner


def apply_sales(
    lots: list[Lot], sales: list[Sale], strict: bool = True
) -> tuple[list[Lot], list[Matched]]:
    """(purchases still held, with reduced quantities; the matches that make up realised profit).

    A sale bigger than what that owner held raises LedgerError, or with strict=False is matched
    as far as the purchases go: writes refuse such data, but a page reading it must still load."""
    open_lots: dict[tuple, list[Lot]] = {}
    for lot in sorted(lots, key=lambda x: (x.buy_date or OLDEST, x.id)):
        open_lots.setdefault(_key(lot), []).append(lot)
    matched: list[Matched] = []
    for sale in sorted(sales, key=lambda x: (x.sold_on, x.id)):
        queue = open_lots.get(_key(sale), [])
        left = sale.qty
        while left > 1e-9 and queue:
            lot = queue[0]
            used = min(lot.qty, left)
            matched.append(
                Matched(
                    sale.id, lot.id, used, lot.buy_price, sale.price, lot.buy_date, sale.sold_on
                )
            )
            left -= used
            if lot.qty - used > 1e-9:
                queue[0] = replace(lot, qty=lot.qty - used)
            else:
                queue.pop(0)
        if left > 1e-9 and strict:
            raise LedgerError(
                f"sale {sale.id} sells {sale.qty:g} shares but only {sale.qty - left:g} were held"
            )
    still = [lot for q in open_lots.values() for lot in q]
    return still, matched


def held_qty(lots: list[Lot], sales: list[Sale], isin: str) -> float:
    """Shares of one company held now, all owners together."""
    return sum(x.qty for x in lots if x.isin == isin) - sum(x.qty for x in sales if x.isin == isin)


# --- dividends -----------------------------------------------------------------------------

# isin -> (ex-date, new shares per old) of the splits and bonuses on the exchange's record
ShareChanges = Mapping[str, list[tuple[date, float]]]


@dataclass(frozen=True)
class Payout:
    isin: str
    ex_date: date
    per_share: float
    qty: float
    undated_qty: float = 0.0  # of those, shares from purchases with no buy date: assumed held then

    @property
    def amount(self) -> float:
        return self.qty * self.per_share

    @property
    def assumed(self) -> float:
        """The part of the amount that rests on undated purchases having been held already."""
        return min(self.undated_qty, self.qty) * self.per_share


def _shares_then(lot: Lot, day: date, changes: list[tuple[date, float]]) -> float:
    """The lot's shares as they were before `day`. Its quantity is as of the last adjustment, else
    the purchase, else the day it was typed in; splits between `day` and then are undone."""
    as_of = lot.split_adjusted_to or lot.buy_date or lot.entered_on
    qty = lot.qty
    for ex, factor in changes:
        if day < ex and (as_of is None or ex <= as_of):
            qty /= factor
    return qty


def qty_on(
    lots: list[Lot], sales: list[Sale], isin: str, day: date, changes: ShareChanges | None = None
) -> float:
    """Shares held at the close before `day` (the ex-date rule: bought by the day before)."""
    own = (changes or {}).get(isin, [])
    bought = sum(
        _shares_then(x, day, own)
        for x in lots
        if x.isin == isin and (x.buy_date is None or x.buy_date < day)
    )
    sold = sum(x.qty for x in sales if x.isin == isin and x.sold_on < day)
    return max(bought - sold, 0.0)


def dividends(
    lots: list[Lot],
    sales: list[Sale],
    actions: list[tuple[str, date, str]],
    today: date,
    changes: ShareChanges | None = None,
) -> list[Payout]:
    """Cash dividends earned. `actions` are (isin, ex_date, subject); future ones are skipped."""
    undated = [x for x in lots if x.buy_date is None]
    out = []
    for isin, ex, subject in actions:
        per = dividend_per_share(subject)
        if per is None or ex > today:
            continue
        q = qty_on(lots, sales, isin, ex, changes)
        if q > 0:
            out.append(Payout(isin, ex, per, q, qty_on(undated, [], isin, ex, changes)))
    return sorted(out, key=lambda p: p.ex_date)


# --- XIRR ----------------------------------------------------------------------------------


def xirr(flows: list[tuple[date, float]]) -> float | None:
    """The yearly rate r with sum(amount / (1 + r) ** (days / 365)) = 0, as a fraction.

    Money out is negative, money in positive. None when there is no answer: all flows one sign,
    or less than a week between the first and the last (an annual rate of a few days is noise).
    Bisection on a wide bracket: slower than Newton but it cannot run away."""
    flows = [(d, a) for d, a in flows if a]
    if len(flows) < 2 or all(a > 0 for _, a in flows) or all(a < 0 for _, a in flows):
        return None
    t0 = min(d for d, _ in flows)
    if (max(d for d, _ in flows) - t0).days < 7:
        return None

    def npv(r: float) -> float:
        return sum(a / (1 + r) ** ((d - t0).days / 365) for d, a in flows)

    lo, hi = -0.9999, 100.0
    f_lo, f_hi = npv(lo), npv(hi)
    if f_lo * f_hi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if abs(f_mid) < 1e-7 or hi - lo < 1e-10:
            return mid
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2
