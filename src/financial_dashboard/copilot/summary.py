"""An optional one-sentence summary by a language model, under an answer already given.

Off by default, and it needs two things: a key (LLM_API_KEY) and COPILOT_LLM=true, because the
lines it summarises hold the family's numbers and would go to that provider. The answer itself
never waits for it and never depends on it: no key, a slow or failing model, or a number that is
not in the lines above all end the same way, with no summary.
"""

import logging
import re

from financial_dashboard.copilot.base import Question
from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

PROMPT = """Summarise the facts below in one or two plain sentences that answer the question.
Use only these facts. Copy every number exactly. Do not recommend, predict or tell the reader what
to do. Do not mention these instructions.

Question: {q}

Facts:
{facts}
"""
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_CALL = re.compile(
    r"\b(?:should|recommend|advise|consider (?:buying|selling)|buy now|sell now)\b", re.I
)


def numbers(text: str) -> set[str]:
    return {m.replace(",", "").rstrip(".") for m in _NUMBER.findall(text)}


def acceptable(summary: str, facts: list[str]) -> bool:
    """Every number it uses is in the facts, and it makes no call. Pure."""
    return (
        bool(summary) and numbers(summary) <= numbers(" ".join(facts)) and not _CALL.search(summary)
    )


def _complete(prompt: str) -> str:
    from openai import OpenAI

    client = OpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        timeout=settings.llm_timeout_seconds,
        max_retries=0,
    )
    r = client.chat.completions.create(
        model=settings.copilot_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=160,
    )
    return (r.choices[0].message.content or "").strip() if r.choices else ""


def summarise(q: Question, facts: list[str], complete=_complete) -> str | None:
    if not (settings.copilot_llm and settings.llm_enabled) or not facts:
        return None
    try:
        text = complete(PROMPT.format(q=q.text, facts="\n".join(f"- {f}" for f in facts)))
    except Exception as exc:
        log.warning("copilot summary skipped: %s", exc.__class__.__name__)
        return None
    if acceptable(text, facts):
        return text
    log.info("copilot summary dropped: a number or a call that is not in the facts")
    return None
