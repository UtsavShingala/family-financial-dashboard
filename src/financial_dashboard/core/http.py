"""One HTTP client for every collector: browser identity, retries, raw-response capture."""

import json
import logging
import time
from pathlib import Path
from typing import Any

import httpx

from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

RETRY_STATUSES = {429, 500, 502, 503, 504}


class Client:
    """Thin wrapper around httpx.Client. Collectors are the only callers."""

    def __init__(self, referer: str | None = None, origin: str | None = None) -> None:
        headers = {
            "User-Agent": settings.user_agent,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
        }
        if referer:
            headers["Referer"] = referer
        if origin:
            headers["Origin"] = origin
        self._client = httpx.Client(
            headers=headers, timeout=settings.http_timeout_seconds, follow_redirects=False
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        """GET with retries on transient failures. Returns the response without raising on 4xx."""
        delay = 1.0
        last: Exception | None = None
        for attempt in range(1, settings.http_max_retries + 1):
            try:
                resp = self._client.get(url, **kwargs)
                if resp.status_code in RETRY_STATUSES and attempt < settings.http_max_retries:
                    log.warning("%s -> %s, retry %d", url, resp.status_code, attempt)
                    time.sleep(delay)
                    delay *= 2
                    continue
                return resp
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                last = exc
                log.warning("%s -> %s, retry %d", url, exc.__class__.__name__, attempt)
                time.sleep(delay)
                delay *= 2
        raise RuntimeError(f"GET failed after retries: {url}") from last

    def get_json(self, url: str, **kwargs: Any) -> Any:
        resp = self.get(url, **kwargs)
        resp.raise_for_status()
        return resp.json()


def save_raw(path: Path, payload: Any) -> Path:
    """Write a raw response under data/raw/. Every collector calls this before parsing anything."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(payload, bytes):
        path.write_bytes(payload)
    else:
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path
