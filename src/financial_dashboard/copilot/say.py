"""Numbers and dates in the words the pages use. Pure."""

from datetime import date, datetime


def _grouped(n: int) -> str:
    """Indian grouping: 1171671 -> 11,71,671."""
    s = str(abs(n))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while head:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ",".join([*parts, tail])


def rs(v: float | None) -> str:
    return "no price" if v is None else f"{'−' if round(v) < 0 else ''}₹{_grouped(round(v))}"


def price(v: float | None) -> str:
    if v is None:
        return "no price"
    whole, _, frac = f"{abs(v):.2f}".partition(".")
    return f"₹{_grouped(int(whole))}" + ("" if frac == "00" else f".{frac}")


def signed_rs(v: float) -> str:
    return f"{'+' if round(v) > 0 else ''}{rs(v)}"


def pct(v: float | None, digits: int = 1) -> str:
    """With its sign: +2.4% / −3.1%."""
    if v is None:
        return "not known"
    r = round(v, digits)
    return f"{'+' if r > 0 else '−' if r < 0 else ''}{abs(r):.{digits}f}%"


def share(v: float, digits: int = 0) -> str:
    """A part of something, no sign: 32%."""
    return f"{v:.{digits}f}%"


def day(v: str | date | datetime | None, year: bool = True) -> str:
    if v is None:
        return "an unknown day"
    d = date.fromisoformat(v[:10]) if isinstance(v, str) else v
    return f"{d.day} {d:%b}" + (f" {d.year}" if year else "")


def names(xs: list[str], most: int = 4) -> str:
    """'A, B and C', or 'A, B, C, D and 3 more'."""
    xs = list(xs)
    if len(xs) > most:
        return f"{', '.join(xs[:most])} and {len(xs) - most} more"
    return xs[0] if len(xs) == 1 else f"{', '.join(xs[:-1])} and {xs[-1]}" if xs else "none"


def count(n: int, one: str, many: str | None = None) -> str:
    return f"{_grouped(n)} {one if n == 1 else many or one + 's'}"
