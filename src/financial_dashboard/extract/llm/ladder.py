"""The model ladder: try each configured model in order until one returns a usable extraction."""

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import yaml

from financial_dashboard.core.settings import settings
from financial_dashboard.extract.llm.schemas.extraction import PROMPT_VERSION, Extraction

log = logging.getLogger(__name__)


class Provider(Protocol):
    def extract(self, model: str, prompt: str) -> Extraction: ...


@dataclass(frozen=True)
class LadderResult:
    extraction: Extraction | None
    model: str | None
    attempts: int
    retry_later: bool  # every failure was a rate limit / outage: worth trying again next sweep
    errors: tuple[str, ...]


@lru_cache
def models_for(task: str) -> tuple[str, ...]:
    doc = yaml.safe_load((settings.config_dir / "models.yaml").read_text(encoding="utf-8")) or {}
    return tuple(doc.get(task) or ())


@lru_cache
def _template() -> str:
    from importlib.resources import files

    return (
        files("financial_dashboard.extract.llm")
        .joinpath("prompts", f"extract_{PROMPT_VERSION}.txt")
        .read_text(encoding="utf-8")
    )


def build_prompt(event_type: str, company: str, headline: str, text: str) -> str:
    body = (text or "").strip()[: settings.llm_max_input_chars]
    return _template().format(
        event_type=event_type,
        company=company or "unknown",
        headline=(headline or "").strip()[:600],
        text=body or "(no text could be extracted from the attachment)",
    )


def run(
    provider: Provider, prompt: str, task: str = "extract", max_attempts: int = 3
) -> LadderResult:
    from financial_dashboard.extract.llm.providers.openai_compat import ProviderError

    errors: list[str] = []
    retry_flags: list[bool] = []
    for attempts, model in enumerate(models_for(task)[:max_attempts], start=1):
        try:
            return LadderResult(
                provider.extract(model, prompt), model, attempts, False, tuple(errors)
            )
        except ProviderError as exc:
            log.info("ladder: %s", exc)
            errors.append(str(exc))
            retry_flags.append(exc.retryable_later)
    return LadderResult(
        None, None, len(errors), bool(retry_flags) and all(retry_flags), tuple(errors)
    )
