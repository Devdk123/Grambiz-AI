"""Configurable rate limiting with bounded in-memory storage and trusted proxy support.

Note: InMemoryRateLimitBackend is intended for local and single-process deployments.
Multi-worker or multi-instance production deployments require a shared store (e.g. Redis)
implementing the RateLimitBackend protocol.
"""

import asyncio
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass
import ipaddress
import math
import time
from typing import Protocol

from fastapi import Depends, HTTPException, Request, status

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class RateLimitDecision:
    """Result of evaluating a single rate-limit check."""

    allowed: bool
    remaining: int
    retry_after_seconds: int


class RateLimitBackend(Protocol):
    """Storage abstraction for rate-limit counters."""

    async def check_and_record(
        self, key: str, limit: int, window_seconds: int
    ) -> RateLimitDecision:
        """Record a request attempt if within limit and return the decision."""
        ...

    def reset(self) -> None:
        """Clear stored counters (primarily for tests)."""
        ...


class InMemoryRateLimitBackend:
    """Bounded in-memory sliding-window rate limiter for single-process operation."""

    def __init__(self, max_keys: int = 10_000) -> None:
        self._max_keys = max(100, max_keys)
        self._lock = asyncio.Lock()
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()

    async def check_and_record(
        self, key: str, limit: int, window_seconds: int
    ) -> RateLimitDecision:
        if limit <= 0 or window_seconds <= 0:
            return RateLimitDecision(allowed=True, remaining=0, retry_after_seconds=0)

        now = time.monotonic()
        cutoff = now - window_seconds

        async with self._lock:
            dq = self._buckets.get(key)
            if dq is None:
                if len(self._buckets) >= self._max_keys:
                    self._buckets.popitem(last=False)
                dq = deque()
                self._buckets[key] = dq
            else:
                self._buckets.move_to_end(key)

            while dq and dq[0] <= cutoff:
                dq.popleft()

            if len(dq) >= limit:
                retry_after = max(1, math.ceil(dq[0] + window_seconds - now))
                return RateLimitDecision(
                    allowed=False, remaining=0, retry_after_seconds=retry_after
                )

            dq.append(now)
            return RateLimitDecision(
                allowed=True,
                remaining=max(0, limit - len(dq)),
                retry_after_seconds=0,
            )

    def reset(self) -> None:
        self._buckets.clear()


def extract_client_ip(request: Request, trusted_proxy_ips: list[str]) -> str:
    """Return the client IP, honoring X-Forwarded-For only from explicit trusted proxies."""
    peer_ip = request.client.host if request.client and request.client.host else "unknown"
    if not trusted_proxy_ips or peer_ip not in trusted_proxy_ips:
        return peer_ip

    xff = request.headers.get("x-forwarded-for")
    if not xff:
        return peer_ip

    trusted_set = set(trusted_proxy_ips)
    candidates = [part.strip() for part in xff.split(",") if part.strip()]
    for raw_ip in reversed(candidates):
        try:
            ipaddress.ip_address(raw_ip)
        except ValueError:
            continue
        if raw_ip not in trusted_set:
            return raw_ip
    return peer_ip


def get_rate_limiter(request: Request) -> RateLimitBackend:
    """Retrieve or lazily initialize the app-scoped rate-limit backend."""
    limiter = getattr(request.app.state, "rate_limiter", None)
    if limiter is None:
        limiter = InMemoryRateLimitBackend()
        request.app.state.rate_limiter = limiter
    return limiter


def rate_limit_by_ip(
    bucket: str, limit_getter: Callable[[Settings], int]
) -> Callable[[Request], object]:
    """Dependency enforcing per-IP rate limits for public endpoints."""

    async def _dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        client_ip = extract_client_ip(request, settings.trusted_proxy_ips)
        limit = limit_getter(settings)
        limiter = get_rate_limiter(request)
        decision = await limiter.check_and_record(
            key=f"{bucket}:ip:{client_ip}",
            limit=limit,
            window_seconds=settings.rate_limit_window_seconds,
        )
        if not decision.allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait before retrying.",
                headers={"Retry-After": str(decision.retry_after_seconds)},
            )

    return _dependency


def rate_limit_by_user(
    bucket: str, limit_getter: Callable[[Settings], int]
) -> Callable[[Request, AuthenticatedUser], object]:
    """Dependency enforcing per-verified-JWT-subject rate limits for protected endpoints."""

    async def _dependency(
        request: Request,
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        limit = limit_getter(settings)
        limiter = get_rate_limiter(request)
        decision = await limiter.check_and_record(
            key=f"{bucket}:user:{current_user.user_id}",
            limit=limit,
            window_seconds=settings.rate_limit_window_seconds,
        )
        if not decision.allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests for this account. Please wait before retrying.",
                headers={"Retry-After": str(decision.retry_after_seconds)},
            )

    return _dependency
