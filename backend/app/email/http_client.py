"""Resilient async HTTP client with exponential backoff, jitter, and rate-limit handling."""

from __future__ import annotations

import asyncio
import random
from typing import Any, Dict, Optional

import httpx


class EmailAPIError(RuntimeError):
    """Base error for email OAuth/REST provider failures."""

    def __init__(self, message: str, status_code: Optional[int] = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


class EmailAuthExpiredError(EmailAPIError):
    """Raised when access/refresh tokens are expired or revoked and require user re-authentication."""


class EmailRateLimitError(EmailAPIError):
    """Raised when provider rate limits persist past retry budget."""


async def request_with_backoff(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    headers: Optional[Dict[str, str]] = None,
    params: Optional[Dict[str, Any]] = None,
    data: Optional[Dict[str, Any]] = None,
    json_body: Optional[Dict[str, Any]] = None,
    max_retries: int = 3,
    base_delay: float = 0.5,
    max_delay: float = 8.0,
) -> httpx.Response:
    """Execute HTTP request with jittered exponential backoff for 429/5xx/network errors."""
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            resp = await client.request(
                method,
                url,
                headers=headers,
                params=params,
                data=data,
                json=json_body,
            )
        except (httpx.TimeoutException, httpx.TransportError, httpx.NetworkError) as exc:
            last_exc = exc
            if attempt >= max_retries:
                raise EmailAPIError(
                    f"Network connectivity failure contacting email provider ({type(exc).__name__}).",
                    status_code=503,
                    retryable=True,
                ) from exc
            delay = min(max_delay, base_delay * (2**attempt)) + random.uniform(0.0, 0.2)
            await asyncio.sleep(delay)
            continue

        if resp.status_code == 401:
            raise EmailAuthExpiredError(
                "Email provider authorization expired or was revoked (HTTP 401).",
                status_code=401,
                retryable=False,
            )

        if resp.status_code == 429 or 500 <= resp.status_code <= 599:
            if attempt >= max_retries:
                if resp.status_code == 429:
                    raise EmailRateLimitError(
                        "Email provider rate limit exceeded after retries (HTTP 429).",
                        status_code=429,
                        retryable=True,
                    )
                raise EmailAPIError(
                    f"Email provider unavailable (HTTP {resp.status_code}) after retries.",
                    status_code=resp.status_code,
                    retryable=True,
                )
            retry_after_raw = resp.headers.get("Retry-After", "").strip()
            delay: float
            try:
                delay = min(max_delay, max(0.1, float(retry_after_raw)))
            except ValueError:
                delay = min(max_delay, base_delay * (2**attempt)) + random.uniform(0.0, 0.25)
            await asyncio.sleep(delay)
            continue

        if resp.status_code >= 400:
            raise EmailAPIError(
                f"Email provider returned HTTP {resp.status_code}: {resp.text[:240]}",
                status_code=resp.status_code,
                retryable=False,
            )

        return resp

    raise EmailAPIError(f"Email request failed: {last_exc}", status_code=503, retryable=True)
