"""One suggested action per holding, from the health check's observations. Pure.

A fixed ladder of written rules, read top to bottom; the first that matches gives the label and
the next one that also matches is mentioned beside it. No score, no model, no probability: the
same facts always give the same label, and the label always comes with the facts behind it.
Fixed rules are also what makes it possible to test them against history later.

Nothing here says buy or sell. The labels a reader sees are facts, not verdicts: a review reads
"Warnings in 2 areas", a hold "No warnings" or "1 warning", a heavy position "28% of the portfolio".
"""

from dataclasses import dataclass, field

from financial_dashboard.portfolio.health import Observation

# thresholds: judgement for now, to be checked against history
TRIM_MIN_WEIGHT_PCT = 25.0
TRIM_TIMES_EQUAL_SHARE = 2.0
REVIEW_MIN_KINDS = 2
REVIEW_MIN_AREAS = 2

WEIGHT_CODES = {"heavy_weight", "very_heavy_weight"}
LIQUIDITY_CODES = {"sme", "illiquid"}
WEAK_TREND_CODES = {"below_long_avg", "weak_both_avgs", "vs_short_avg"}

# Several observations can describe one problem, so warnings are counted by kind: a stock is
# only reviewed when genuinely different kinds of evidence point the same way.
#
# "Below its averages" and "far from its high" are the same fact told twice — in a falling market
# almost every stock trips both — so they are one kind, "price weakness". Counting them as two
# put 34 of 76 holdings under review, which is not a shortlist. Valuation and profits come from
# the company's accounts rather than its price, so they are genuinely separate evidence.
KIND = {
    **dict.fromkeys(WEAK_TREND_CODES, "price weakness"),
    "far_from_high": "price weakness",
    "lags_index": "behind the market",
    "big_loss": "loss on your price",
    "dear_vs_industry": "expensive",
    "dear_price": "expensive",
    "loss_making": "no profit",
    "weak_returns": "weak returns",
    "promoters_selling": "promoters selling",
}

# Where each kind comes from. A review asks for agreement between two of these three, because
# within one of them the signs move together: a stock below its averages is usually also off its
# high and behind the index, and that is one opinion repeated, not three.
#
# A loss on the family's own buy price is the price too, measured from the day of purchase: a
# stock that fell 25% is below its averages and below what was paid for it, one fall seen twice.
# Counting it as its own area put 13 of 76 holdings under review on price alone (Nov 2026). It is
# still shown as a warning; it just cannot make a review without the accounts or the owners.
CATEGORY = {
    "price weakness": "price",
    "behind the market": "price",
    "loss on your price": "price",
    "expensive": "the accounts",
    "no profit": "the accounts",
    "weak returns": "the accounts",
    "promoters selling": "who owns it",
}

LABELS = {
    "watch_results": "Results due",
    "hard_to_exit": "Trades thinly",
}


def weight_label(weight_pct: float) -> str:
    """What a heavy position shows: its size, never what to do about it."""
    return f"{weight_pct:.0f}% of the portfolio"


def warnings_label(n: int) -> str:
    """What a hold shows: how many warnings, never a verdict."""
    return "No warnings" if n == 0 else f"{n} warning{'s' if n > 1 else ''}"


def areas_label(n: int) -> str:
    """What a review shows: in how many separate areas the warnings agree."""
    return f"Warnings in {n} areas"


@dataclass(frozen=True)
class Action:
    code: str
    label: str
    why: str
    reasons: list[str] = field(default_factory=list)
    also: str | None = None


def trim_threshold(n_positions: int) -> float:
    """A stock is 'too big' relative to how many there are: 25%, or twice an equal share."""
    equal_share = 100 / n_positions if n_positions else 100
    return max(TRIM_MIN_WEIGHT_PCT, TRIM_TIMES_EQUAL_SHARE * equal_share)


def _matches(obs: list[Observation], weight_pct: float | None, n_positions: int) -> list[Action]:
    """Every rule that applies, in ladder order."""
    by_code = {o.code: o for o in obs}
    cautions = [o for o in obs if o.tone == "caution"]
    # the stock's own condition: its weight and how it trades are separate questions
    stock_cautions = [o for o in cautions if o.code not in WEIGHT_CODES | LIQUIDITY_CODES]
    found: list[Action] = []

    if "results_soon" in by_code:
        found.append(
            Action(
                "watch_results",
                LABELS["watch_results"],
                "Results are due soon, and results days are when prices move most.",
                [by_code["results_soon"].text],
            )
        )

    limit = trim_threshold(n_positions)
    if weight_pct is not None and weight_pct >= limit and n_positions > 1:
        found.append(
            Action(
                "trim",
                weight_label(weight_pct),
                f"It is {weight_pct:.0f}% of the portfolio; the line for {n_positions} stocks is "
                f"{limit:.0f}%. This is about how much rides on one company, "
                "not about the company being bad.",
                [o.text for o in cautions if o.code in WEIGHT_CODES],
            )
        )

    kinds = sorted({KIND.get(o.code, o.code) for o in stock_cautions})
    areas = {CATEGORY.get(k) for k in kinds} - {None}
    if len(kinds) >= REVIEW_MIN_KINDS and len(areas) >= REVIEW_MIN_AREAS:
        why = f"{len(kinds)} different warning signs at once: {', '.join(kinds)}."
        found.append(
            Action(
                "review",
                areas_label(len(areas)),
                why + " Look at why you hold it and whether that reason still stands.",
                [o.text for o in stock_cautions],
            )
        )

    liquidity = [o for o in cautions if o.code in LIQUIDITY_CODES]
    if liquidity and stock_cautions:
        found.append(
            Action(
                "hard_to_exit",
                LABELS["hard_to_exit"],
                "It has a warning sign and few shares trade, so a sale can take days or move "
                "the price.",
                [o.text for o in liquidity + stock_cautions],
            )
        )
    return found


def decide(obs: list[Observation], weight_pct: float | None, n_positions: int) -> Action:
    found = _matches(obs, weight_pct, n_positions)
    if not found:
        # warnings are shown, not hidden: "hold" must not read as "all clear" when it is not
        cautions = [o for o in obs if o.tone == "caution"]
        if cautions:
            kinds = sorted({KIND.get(o.code, o.code) for o in cautions})
            areas = sorted({CATEGORY.get(k) for k in kinds} - {None})
            why = (
                "One warning sign, which is not enough on its own. Keep an eye on it."
                if len(kinds) <= 1
                else f"Warning signs, but they all say the same thing about {areas[0]}. "
                "One area on its own is not enough to act on."
                if len(areas) == 1
                else "Warning signs that do not yet add up to a case. Keep an eye on it."
            )
            return Action("hold", warnings_label(len(cautions)), why, [o.text for o in cautions])
        good = [o.text for o in obs if o.tone == "good"]
        return Action(
            "hold", warnings_label(0), "Nothing here calls for attention right now.", good[:2]
        )
    first = found[0]
    also = f"It would also be flagged: {found[1].label.lower()}." if len(found) > 1 else None
    return Action(first.code, first.label, first.why, first.reasons, also)
