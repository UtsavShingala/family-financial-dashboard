from datetime import date, datetime

from financial_dashboard.classify.stage1 import classify, event_config
from financial_dashboard.core.time import IST
from financial_dashboard.extract import evidence
from financial_dashboard.extract.llm import ladder
from financial_dashboard.extract.llm.providers.openai_compat import ProviderError
from financial_dashboard.extract.llm.schemas.extraction import Extraction, json_schema
from financial_dashboard.extract.service import extract_event, wants_llm
from financial_dashboard.score.materiality import score_event, weights
from financial_dashboard.score.moved import reaction_day

TEXT = (
    "Sub: Receipt of order. We are pleased to inform that the Company has received an order "
    "worth Rs. 161 crores from  an International Entity, to be executed over 18 months."
)


def make(**kw) -> Extraction:
    base = {
        "is_material_event": True,
        "summary": "The company received an order worth Rs 161 crore from an international client.",
        "amount": 161.0,
        "unit": "crore",
        "currency": "INR",
        "value_cr": 161.0,
        "counterparty": "International Entity",
        "execution_period_months": 18,
        "is_repeat_customer": None,
        "rating_action": None,
        "evidence_value": "received an order worth Rs. 161 crores from an International Entity",
        "evidence_summary": "the Company has received an order worth Rs. 161 crores",
        "confidence": 0.9,
    }
    return Extraction(**{**base, **kw})


class FakeProvider:
    def __init__(self, result=None, fail_first: int = 0, retryable: bool = True):
        self.result, self.fail_first, self.retryable, self.calls = result, fail_first, retryable, []

    def extract(self, model: str, prompt: str) -> Extraction:
        self.calls.append(model)
        if len(self.calls) <= self.fail_first or self.result is None:
            raise ProviderError(f"{model}: rate limited", retryable_later=self.retryable)
        return self.result


def test_schema_is_strict_mode_compatible():
    s = json_schema()
    assert s["additionalProperties"] is False
    assert set(s["required"]) == set(s["properties"])


def test_evidence_is_whitespace_and_quote_insensitive_but_not_forgiving():
    assert evidence.is_verbatim("order worth Rs. 161 crores from an International", TEXT)
    assert evidence.is_verbatim("ORDER  WORTH\nRs. 161 crores", TEXT)
    assert not evidence.is_verbatim("order worth Rs. 1,610 crores", TEXT)
    assert not evidence.is_verbatim("Rs. 161", TEXT)  # too short to count as evidence
    assert evidence.amount_in_quote(161.0, "worth Rs. 161 crores")
    assert not evidence.amount_in_quote(1610.0, "worth Rs. 161 crores")


def test_cost_rule_small_sized_orders_skip_the_model():
    sized_small = extract_event("ORDER_WIN", "X", "order worth Rs. 10 crore", "", 5000.0, None, 0)
    assert sized_small.method == "regex" and sized_small.needs_llm is False
    assert wants_llm("ACQUISITION", sized_small, 5000.0) is True
    big = extract_event("ORDER_WIN", "X", "order worth Rs. 161 crore", "", 114.0, None, 0)
    assert big.needs_llm is True  # 141% of mcap: wants confirmation, but no provider


def test_verified_model_value_is_kept_with_its_model_name():
    p = FakeProvider(make())
    r = extract_event("ORDER_WIN", "Methodhub", "Receipt of order", TEXT, 114.0, p, 10)
    assert r.method == "llm" and r.value_cr == 161.0 and r.evidence_verified is True
    assert r.summary and r.execution_period_months == 18 and r.llm_calls == 1
    assert r.model == ladder.models_for("extract")[0]


def test_hallucinated_value_is_discarded_and_regex_value_survives():
    lie = make(amount=1610.0, value_cr=1610.0, evidence_value="order worth Rs. 1,610 crores")
    r = extract_event(
        "ORDER_WIN", "Methodhub", "Receipt of order", TEXT, 114.0, FakeProvider(lie), 10
    )
    assert r.method == "llm" and r.value_cr == 161.0 and r.evidence_source == "pdf"
    assert r.evidence_verified is False


def test_not_material_clears_the_value():
    # the real case: filed under "Award of Order" but it is a ministry's order, with no amount
    text = (
        "Pursuant to Regulation 30 we inform that the Ministry of Corporate Affairs has passed "
        "an order against the Company pertaining to a delay in filing Form MGT-14."
    )
    ex = make(
        is_material_event=False,
        summary="A ministry passed an order about a delay in a statutory filing.",
        amount=None,
        unit=None,
        currency=None,
        value_cr=None,
        evidence_value=None,
        evidence_summary="the Ministry of Corporate Affairs has passed an order against the Company",
    )
    r = extract_event("ORDER_WIN", "AstraZeneca", "Intimation", text, 16878.0, FakeProvider(ex), 10)
    assert r.method == "llm" and r.is_material_event is False and r.value_cr is None
    assert r.evidence_verified is True and r.summary
    sc = score_event("ORDER_WIN", r.value_cr, 16878.0, False, False, None, r.is_material_event)
    assert sc.tier == "NOT_MATERIAL" and sc.materiality == 0.0


def test_ladder_falls_through_and_flags_retry_when_everything_is_rate_limited():
    p = FakeProvider(make(), fail_first=1)
    res = ladder.run(p, "prompt")
    assert res.extraction is not None and res.attempts == 2
    assert res.model == ladder.models_for("extract")[1]
    dead = ladder.run(FakeProvider(None), "prompt")
    assert dead.extraction is None and dead.retry_later is True and dead.attempts == 3
    r = extract_event("ACQUISITION", "X", "Acquisition", TEXT, 100.0, FakeProvider(None), 10)
    assert r.method == "regex" and r.needs_llm is True and r.llm_calls == 3


def test_no_budget_means_no_calls():
    p = FakeProvider(make())
    r = extract_event("ACQUISITION", "X", "Acquisition", TEXT, 100.0, p, 0)
    assert p.calls == [] and r.needs_llm is True


def test_taxonomy_new_types_and_extract_flags():
    assert (
        classify({"CATEGORYNAME": "Company Update", "SUBCATNAME": "Acquisition"}) == "ACQUISITION"
    )
    assert classify({"CATEGORYNAME": " Corp Action", "SUBCATNAME": "Dividend"}) == "DIVIDEND"
    assert classify({"CATEGORYNAME": "Result", "SUBCATNAME": "Financial Results"}) == "RESULT"
    assert event_config("ORDER_WIN").extract and not event_config("RESULT").extract
    assert (
        classify({"CATEGORYNAME": "Company Update", "SUBCATNAME": "Newspaper Publication"}) is None
    )


def test_materiality_orders_big_ratio_above_small_and_uses_config_version():
    big = score_event("ORDER_WIN", 161.0, 114.0, True, False)
    small = score_event("ORDER_WIN", 10.0, 5000.0, False, False)
    unsized = score_event("CREDIT_RATING", None, 5000.0, False, False)
    assert big.materiality > small.materiality > unsized.materiality > 0
    assert big.tier == "EXTREME" and big.alertable is False  # SME is never alertable
    assert big.weights_version == weights().version == 2


def test_reaction_day_rules():
    days = [date(2026, 9, 17), date(2026, 9, 18), date(2026, 9, 21)]
    at = lambda d, h, m: datetime(2026, 9, d, h, m, tzinfo=IST)  # noqa: E731
    assert reaction_day(at(18, 11, 5), days) == date(2026, 9, 18)  # in hours -> same day
    assert reaction_day(at(18, 18, 30), days) == date(2026, 9, 21)  # after close -> next session
    assert reaction_day(at(19, 10, 0), days) == date(2026, 9, 21)  # Saturday -> Monday
    assert reaction_day(at(21, 16, 0), days) is None  # next session not in our data yet


def test_only_order_wins_may_be_sized_by_regex():
    text = (
        "CRISIL has reaffirmed its rating on the bank facilities of Rs. 5,071 crore of the Company."
    )
    rating = extract_event("CREDIT_RATING", "X", "Credit Rating", text, 40.0, None, 0)
    assert rating.value_cr == 5071.0 and rating.scorable_value_cr is None
    acq = extract_event("ACQUISITION", "X", "Acquisition for Rs. 90 crore", "", 100.0, None, 0)
    assert acq.value_cr == 90.0 and acq.scorable_value_cr is None  # regex only: not trusted
    verified = extract_event("ACQUISITION", "X", "h", TEXT, 100.0, FakeProvider(make()), 5)
    assert verified.scorable_value_cr == 161.0  # model value that passed the evidence check
    order = extract_event("ORDER_WIN", "X", "order worth Rs. 10 crore", "", 5000.0, None, 0)
    assert order.scorable_value_cr == 10.0
