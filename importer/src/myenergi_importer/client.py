"""Read-only client for the myenergi cloud (FR-017).

Only GET requests are ever sent: the underlying HTTP client is private and the only request
method exposed is `get` / `get_json`.
"""

from __future__ import annotations

import time
from typing import Any, Self

import httpx

DIRECTOR_HOST = "director.myenergi.net"


class MyenergiError(RuntimeError):
    """The cloud answered with an unexpected status."""


class AuthError(MyenergiError):
    """The cloud refused the hub serial / API key (401 or 403)."""


class RateLimitError(MyenergiError):
    """The cloud asked us to slow down (429)."""

    def __init__(self, message: str, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class MyenergiClient:
    def __init__(
        self,
        hub_serial: str,
        api_key: str,
        *,
        timeout: float = 20.0,
        min_interval: float = 0.0,
    ) -> None:
        self._http = httpx.Client(
            auth=httpx.DigestAuth(hub_serial, api_key),
            timeout=timeout,
            headers={"User-Agent": "myenergi-importer/0.1 (read-only)"},
        )
        self._host = DIRECTOR_HOST
        self._min_interval = min_interval
        self._last_request = 0.0

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self._http.close()

    @property
    def host(self) -> str:
        return self._host

    def get(self, path: str) -> httpx.Response:
        """GET `path` on the hub's server, following the director's server assignment."""
        wait = self._min_interval - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        response = self._http.get(f"https://{self._host}{path}")
        self._last_request = time.monotonic()
        assigned = response.headers.get("x_myenergi-asn")
        if assigned and assigned != self._host:
            self._host = assigned
            response = self._http.get(f"https://{self._host}{path}")
            self._last_request = time.monotonic()
        return response

    def get_json(self, path: str) -> Any:
        response = self.get(path)
        if response.status_code in (401, 403):
            raise AuthError(f"access refused ({response.status_code}) for {path}")
        if response.status_code == 429:
            retry = response.headers.get("Retry-After", "")
            raise RateLimitError(
                f"rate limited for {path}", int(retry) if retry.isdigit() else None
            )
        if response.status_code != 200:
            raise MyenergiError(f"unexpected status {response.status_code} for {path}")
        return response.json()
