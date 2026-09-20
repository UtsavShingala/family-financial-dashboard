"""OpenAI-compatible chat provider. OpenRouter, OpenAI, DeepSeek, MiniMax, Gemini's compat
endpoint and others all speak this protocol; the provider is a base URL plus a key."""

import logging

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError
from pydantic import ValidationError

from financial_dashboard.core.settings import settings
from financial_dashboard.extract.llm.schemas.extraction import Extraction, json_schema

log = logging.getLogger(__name__)


class ProviderError(Exception):
    """Anything that means 'try the next model': rate limit, outage, bad JSON, schema mismatch."""

    def __init__(self, message: str, retryable_later: bool = False) -> None:
        super().__init__(message)
        self.retryable_later = retryable_later  # rate limits / outages: worth another try later


class OpenAICompatProvider:
    def __init__(self, base_url: str | None = None, api_key: str | None = None) -> None:
        self._client = OpenAI(
            base_url=base_url or settings.llm_base_url,
            api_key=api_key or settings.llm_api_key,
            timeout=settings.llm_timeout_seconds,
            max_retries=0,  # the ladder decides what happens next, not the SDK
        )

    def extract(self, model: str, prompt: str) -> Extraction:
        schema = {"name": "extraction", "strict": True, "schema": json_schema()}
        try:
            try:
                resp = self._client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                    response_format={"type": "json_schema", "json_schema": schema},
                    temperature=0,
                    max_tokens=900,
                )
            except APIStatusError as exc:
                # some hosts reject json_schema; plain JSON mode + our own validation still works
                if exc.status_code != 400:
                    raise
                log.info("%s rejected json_schema, retrying in json_object mode", model)
                resp = self._client.chat.completions.create(
                    model=model,
                    messages=[
                        {
                            "role": "user",
                            "content": prompt
                            + "\n\nReply with one JSON object matching this JSON schema:\n"
                            + str(json_schema()),
                        }
                    ],
                    response_format={"type": "json_object"},
                    temperature=0,
                    max_tokens=900,
                )
        except RateLimitError as exc:
            raise ProviderError(f"{model}: rate limited", retryable_later=True) from exc
        except (APIConnectionError, APITimeoutError) as exc:
            raise ProviderError(f"{model}: {exc.__class__.__name__}", retryable_later=True) from exc
        except APIStatusError as exc:
            raise ProviderError(
                f"{model}: HTTP {exc.status_code}", retryable_later=exc.status_code >= 500
            ) from exc

        content = (resp.choices[0].message.content or "").strip() if resp.choices else ""
        if not content:
            raise ProviderError(f"{model}: empty response")
        try:
            return Extraction.model_validate_json(content)
        except ValidationError as exc:
            raise ProviderError(f"{model}: invalid JSON ({exc.error_count()} errors)") from exc
