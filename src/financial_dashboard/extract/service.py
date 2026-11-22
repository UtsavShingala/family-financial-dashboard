"""Tiered extraction for one filing: regex first, the model ladder when it earns its cost,
and nothing the model says is kept unless it can be found verbatim in the filing."""

import logging
from dataclasses import dataclass

from financial_dashboard.extract import evidence
from financial_dashboard.extract.llm import ladder
from financial_dashboard.extract.llm.schemas.extraction import PROMPT_VERSION, Extraction
from financial_dashboard.extract.rules.counterparty import counterparty as rule_counterparty
from financial_dashboard.extract.rules.order_win import OrderValue, extract_order_value

log = logging.getLogger(__name__)

VERIFY_RATIO = 0.15  # regex found a value this large vs market cap -> have a model confirm it


@dataclass
class ExtractResult:
    event_type: str
    method: str = "regex"  # regex | llm | none
    model: str | None = None
    value_cr: float | None = None
    amount: float | None = None
    unit: str | None = None
    currency: str | None = None
    evidence: str | None = None
    evidence_source: str | None = None  # headline | pdf | llm
    summary: str | None = None
    counterparty: str | None = None
    execution_period_months: int | None = None
    is_repeat_customer: bool | None = None
    rating_action: str | None = None
    confidence: float | None = None
    is_material_event: bool | None = None
    evidence_verified: bool | None = None  # None = no model involved
    needs_llm: bool = False  # wanted a model but none was available; retry on a later sweep
    llm_calls: int = 0
    prompt_version: str | None = None

    @property
    def scorable_value_cr(self) -> float | None:
        """The value allowed into the materiality ratio.

        A regex amount is only trustworthy for order wins. Elsewhere the first rupee figure in
        the text is often something else (a rated loan facility, a past-year turnover), so other
        types need a model value that passed the evidence check. A credit rating is never sized:
        what matters there is the rating action, not the facility amount.
        """
        if self.event_type == "CREDIT_RATING":
            return None
        if self.event_type == "ORDER_WIN" or self.evidence_source == "llm":
            return self.value_cr
        return None


def _from_regex(event_type: str, ov: OrderValue | None) -> ExtractResult:
    if ov is None:
        return ExtractResult(event_type, method="none")
    return ExtractResult(
        event_type,
        method="regex",
        value_cr=ov.value_cr,
        amount=ov.amount,
        unit=ov.unit,
        currency=ov.currency,
        evidence=ov.evidence,
        evidence_source=ov.source,
    )


def wants_llm(event_type: str, regex: ExtractResult, mcap_cr: float | None) -> bool:
    """Cost rule. Small order wins that regex already sized need no model. Everything else does:
    unsized filings, non-order event types (regex is unreliable there), and large claims."""
    if event_type != "ORDER_WIN":
        return True
    if regex.value_cr is None:
        return True
    return bool(mcap_cr and mcap_cr > 0 and regex.value_cr / mcap_cr >= VERIFY_RATIO)


def verify(ex: Extraction, source: str) -> tuple[Extraction, bool]:
    """Apply the evidence rules. Returns the (possibly stripped) extraction and whether the
    summary quote held. A value whose quote or number cannot be found is removed, not trusted."""
    summary_ok = evidence.is_verbatim(ex.evidence_summary, source)
    value_ok = (
        ex.amount is not None
        and evidence.is_verbatim(ex.evidence_value, source)
        and evidence.amount_in_quote(ex.amount, ex.evidence_value)
    )
    if not value_ok:
        ex = ex.model_copy(
            update={
                "amount": None,
                "unit": None,
                "currency": None,
                "value_cr": None,
                "evidence_value": None,
            }
        )
    elif ex.currency != "INR":
        ex = ex.model_copy(update={"value_cr": None})
    return ex, summary_ok


def extract_event(
    event_type: str,
    company: str,
    headline: str | None,
    text: str | None,
    mcap_cr: float | None,
    provider: ladder.Provider | None,
    llm_budget: int,
) -> ExtractResult:
    """`provider` is None when no API key is configured; `llm_budget` is calls left today."""
    regex = _from_regex(event_type, extract_order_value(headline, text))
    if event_type == "ORDER_WIN":
        # who awarded it, by rules: the PDF's disclosure table, its subject line, the headline
        regex.counterparty = rule_counterparty(headline or "", text or "", company)
    if not wants_llm(event_type, regex, mcap_cr):
        return regex
    if provider is None or llm_budget <= 0:
        regex.needs_llm = True
        return regex

    source = f"{headline or ''}\n{text or ''}"
    res = ladder.run(provider, ladder.build_prompt(event_type, company, headline or "", text or ""))
    regex.llm_calls = res.attempts
    if res.extraction is None:
        regex.needs_llm = res.retry_later
        return regex

    ex, summary_ok = verify(res.extraction, source)
    out = ExtractResult(
        event_type,
        method="llm",
        model=res.model,
        llm_calls=res.attempts,
        prompt_version=PROMPT_VERSION,
        is_material_event=ex.is_material_event,
        summary=ex.summary[:300] if summary_ok else None,
        counterparty=((ex.counterparty or None) and ex.counterparty[:200]) or regex.counterparty,
        execution_period_months=ex.execution_period_months,
        is_repeat_customer=ex.is_repeat_customer,
        rating_action=ex.rating_action,
        confidence=ex.confidence,
        evidence_verified=summary_ok and (ex.amount is not None or res.extraction.amount is None),
    )
    if ex.amount is not None:  # model value survived the evidence check
        out.amount, out.unit, out.currency = ex.amount, ex.unit, ex.currency
        out.value_cr, out.evidence, out.evidence_source = ex.value_cr, ex.evidence_value, "llm"
    elif regex.amount is not None:  # fall back to the regex value, which carries its own quote
        out.amount, out.unit, out.currency = regex.amount, regex.unit, regex.currency
        out.value_cr, out.evidence = regex.value_cr, regex.evidence
        out.evidence_source = regex.evidence_source
    if ex.is_material_event is False:  # a regulator's "order" is not an order win
        out.value_cr = None
    return out
