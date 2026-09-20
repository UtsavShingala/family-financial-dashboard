"""The one structured-output schema every model in the ladder must fill.

All fields are required and nullable rather than optional: strict JSON-schema mode on
OpenAI-compatible APIs demands every property in `required` and `additionalProperties: false`.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PROMPT_VERSION = "v1"

Currency = Literal["INR", "USD", "EUR", "GBP", "OTHER"]
Unit = Literal["crore", "lakh", "million", "billion", "plain"]
RatingAction = Literal["UPGRADE", "DOWNGRADE", "REAFFIRM", "NEW", "WITHDRAWN"]


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_material_event: bool = Field(
        description="False when the filing is not a business event of the stated type, e.g. an "
        "'order' that is a court, tax or regulator's order, or a routine procedural notice."
    )
    summary: str = Field(
        description="One plain-language sentence, max 200 characters, stating what happened. "
        "No opinion, no prediction, no words about the share price."
    )
    amount: float | None = Field(description="The headline money figure exactly as written.")
    unit: Unit | None = Field(description="Unit the amount is written in; 'plain' = full rupees.")
    currency: Currency | None
    value_cr: float | None = Field(
        description="The amount in INR crore. Only when currency is INR; else null."
    )
    counterparty: str | None = Field(description="Customer, target, lender or rating agency.")
    execution_period_months: int | None
    is_repeat_customer: bool | None = Field(
        description="True only if the filing itself says this is a repeat/existing customer."
    )
    rating_action: RatingAction | None = Field(description="Only for credit-rating filings.")
    evidence_value: str | None = Field(
        description="Verbatim quote from the filing containing the amount. Copy, do not rephrase."
    )
    evidence_summary: str = Field(
        description="Verbatim quote from the filing that supports the summary. Copy exactly."
    )
    confidence: float = Field(ge=0, le=1)


def json_schema() -> dict:
    """Schema for `response_format`. Pydantic already marks every field required here."""
    return Extraction.model_json_schema()
