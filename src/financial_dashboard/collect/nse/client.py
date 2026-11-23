"""NSE JSON client: cookie warm-up, browser headers, re-warm on 401/403, routes from config."""

import logging
from typing import Any

import httpx

from financial_dashboard.core.http import Client
from financial_dashboard.core.routes import route

log = logging.getLogger(__name__)


class NseClient:
    def __init__(self) -> None:
        self.base = route("nse", "base")
        self._c = Client(referer=self.base + "/")
        self._warm = False

    def close(self) -> None:
        self._c.close()

    def __enter__(self) -> "NseClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def warm(self) -> None:
        """Hit an HTML page so Akamai/NSE set their cookies on our jar. Status is irrelevant."""
        try:
            self._c.get(self.base + route("nse", "warm_path"), headers={"Accept": "text/html"})
        except RuntimeError as exc:
            log.warning("warm-up failed: %s", exc)
        self._warm = True

    def get_json(self, key: str, params: dict[str, Any] | None = None) -> Any:
        """GET /api/<route key>. On 401/403 or a non-JSON body, warm up once and retry."""
        return self._get(key, params, "json").json()

    def get_csv(self, key: str, params: dict[str, Any] | None = None) -> str:
        """The same route's CSV download (`csv=true`). Unlike the JSON answer, which some routes
        cut at 70 rows, the CSV holds the whole range."""
        resp = self._get(key, dict(params or {}, csv="true"), "csv")
        return resp.content.decode("utf-8-sig", errors="replace")

    def _get(self, key: str, params: dict[str, Any] | None, kind: str) -> httpx.Response:
        url = self.base + route("nse", key)
        if not self._warm:
            self.warm()
        for attempt in (1, 2):
            resp = self._c.get(url, params=params)
            if resp.status_code in (401, 403) or kind not in resp.headers.get("content-type", ""):
                if attempt == 1:
                    log.info("%s -> %s, re-warming", key, resp.status_code)
                    self.warm()
                    continue
                raise httpx.HTTPStatusError(
                    f"{key}: {resp.status_code} {resp.headers.get('content-type')}",
                    request=resp.request,
                    response=resp,
                )
            resp.raise_for_status()
            return resp
        raise RuntimeError("unreachable")

    def get_bytes(self, url: str) -> bytes | None:
        """Plain download from nsearchives (no cookies needed). None on 404."""
        resp = self._c.get(url)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.content
