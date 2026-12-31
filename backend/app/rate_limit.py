"""Thread-safe in-memory sliding-window rate limiter with bounded memory."""

from __future__ import annotations

import ipaddress
import math
import threading
import time
from collections import OrderedDict, deque

from fastapi import Request

from app.config import get_settings

RATE_LIMIT_DETAIL = "Слишком много запросов. Подождите немного и повторите попытку."
DAILY_LIMIT_DETAIL = "Достигнут суточный лимит скачиваний с вашего IP. Попробуйте снова позже."


class RateLimitExceededError(Exception):
    """Raised when a client exceeds the per-IP request rate limit."""

    def __init__(self, retry_after: int, detail: str = RATE_LIMIT_DETAIL) -> None:
        super().__init__(detail)
        self.retry_after = max(1, retry_after)
        self.detail = detail
        self.error_code = "RATE_LIMITED"


def _parse_ip(raw: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    candidate = raw.strip()
    if not candidate:
        return None
    if candidate.startswith("[") and "]" in candidate:
        candidate = candidate[1 : candidate.index("]")]
    try:
        return ipaddress.ip_address(candidate)
    except ValueError:
        return None


def _is_public_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip.is_global
        and not (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        )
    )


def get_client_ip(request: Request) -> str:
    """Extract client IP safely using trusted proxy headers without spoofing bypasses."""
    settings = get_settings()
    if settings.trust_cloudflare_headers:
        cf_ip_raw = request.headers.get("cf-connecting-ip")
        if cf_ip_raw:
            cf_ip = _parse_ip(cf_ip_raw)
            if cf_ip is not None:
                return str(cf_ip)

    real_ip_raw = request.headers.get("x-real-ip")
    if real_ip_raw:
        real_ip = _parse_ip(real_ip_raw)
        if real_ip is not None and _is_public_ip(real_ip):
            return str(real_ip)

    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        valid_ips: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
        for part in reversed(forwarded_for.split(",")):
            parsed = _parse_ip(part)
            if parsed is not None:
                if _is_public_ip(parsed):
                    return str(parsed)
                valid_ips.append(parsed)
        if valid_ips:
            return str(valid_ips[0])

    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class SlidingWindowRateLimiter:
    """Bounded per-key sliding-window rate limiter safe for async and threaded callers."""

    def __init__(
        self,
        window_seconds: float = 60.0,
        max_tracked_ips: int = 5000,
        prune_interval_seconds: float = 60.0,
    ) -> None:
        self._window_seconds = window_seconds
        self._max_tracked_ips = max(1, max_tracked_ips)
        self._prune_interval_seconds = prune_interval_seconds
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()
        self._last_prune_at: float | None = None

    @property
    def tracked_count(self) -> int:
        with self._lock:
            return len(self._buckets)

    def _prune_locked(self, now: float) -> int:
        cutoff = now - self._window_seconds
        removed = 0
        for key in list(self._buckets.keys()):
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if not bucket:
                del self._buckets[key]
                removed += 1
        self._last_prune_at = now
        return removed

    def prune(self, now: float | None = None) -> int:
        """Remove expired timestamps and empty buckets."""
        current_time = time.monotonic() if now is None else now
        with self._lock:
            return self._prune_locked(current_time)

    def check(self, key: str, limit: int, now: float | None = None) -> tuple[bool, int]:
        """Record a request if under limit; otherwise return (False, retry_after_seconds)."""
        if limit <= 0:
            return True, 0

        current_time = time.monotonic() if now is None else now
        cutoff = current_time - self._window_seconds

        with self._lock:
            if self._last_prune_at is None:
                self._last_prune_at = current_time
            elif (current_time - self._last_prune_at) >= self._prune_interval_seconds:
                self._prune_locked(current_time)

            bucket = self._buckets.get(key)
            if bucket is not None:
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()
                if len(bucket) >= limit:
                    retry_after = max(
                        1, math.ceil(bucket[0] + self._window_seconds - current_time)
                    )
                    self._buckets.move_to_end(key)
                    return False, retry_after
                self._buckets.move_to_end(key)
            else:
                if len(self._buckets) >= self._max_tracked_ips:
                    self._prune_locked(current_time)
                    while len(self._buckets) >= self._max_tracked_ips:
                        self._buckets.popitem(last=False)
                bucket = deque()
                self._buckets[key] = bucket

            bucket.append(current_time)
            return True, 0

    def peek_remaining(
        self, key: str, limit: int, now: float | None = None
    ) -> tuple[int, int]:
        """Return (remaining, reset_seconds) without consuming a quota slot."""
        if limit <= 0:
            return 0, 0
        current_time = time.monotonic() if now is None else now
        cutoff = current_time - self._window_seconds
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                return limit, 0
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if not bucket:
                del self._buckets[key]
                return limit, 0
            remaining = max(0, limit - len(bucket))
            reset_seconds = max(1, math.ceil(bucket[0] + self._window_seconds - current_time))
            return remaining, reset_seconds

    def clear(self) -> None:
        """Clear all tracked rate-limit buckets."""
        with self._lock:
            self._buckets.clear()
            self._last_prune_at = None


rate_limiter = SlidingWindowRateLimiter(window_seconds=60.0, max_tracked_ips=5000)
daily_download_limiter = SlidingWindowRateLimiter(
    window_seconds=86400.0,
    max_tracked_ips=10000,
    prune_interval_seconds=300.0,
)


def _enforce_rate_limit(request: Request, scope: str, limit: int) -> None:
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return
    client_ip = get_client_ip(request)
    allowed, retry_after = rate_limiter.check(f"{scope}:{client_ip}", limit)
    if not allowed:
        raise RateLimitExceededError(retry_after=retry_after)


def enforce_extract_rate_limit(request: Request) -> None:
    """FastAPI dependency enforcing per-IP rate limit on /api/v1/extract."""
    settings = get_settings()
    _enforce_rate_limit(request, "extract", settings.rate_limit_extract_per_min)


def enforce_download_rate_limit(request: Request) -> None:
    """FastAPI dependency enforcing per-minute and daily per-IP quotas on downloads/jobs."""
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return
    client_ip = get_client_ip(request)

    # Check daily quota first without consuming a per-minute slot if already exhausted
    daily_limit = settings.rate_limit_download_per_day
    if daily_limit > 0:
        remaining, reset_sec = daily_download_limiter.peek_remaining(
            f"download_day:{client_ip}", daily_limit
        )
        if remaining <= 0:
            raise RateLimitExceededError(
                retry_after=max(1, reset_sec),
                detail=DAILY_LIMIT_DETAIL,
            )

    allowed_min, retry_after_min = rate_limiter.check(
        f"download:{client_ip}", settings.rate_limit_download_per_min
    )
    if not allowed_min:
        raise RateLimitExceededError(retry_after=retry_after_min)

    if daily_limit > 0:
        allowed_day, retry_after_day = daily_download_limiter.check(
            f"download_day:{client_ip}", daily_limit
        )
        if not allowed_day:
            raise RateLimitExceededError(
                retry_after=retry_after_day,
                detail=DAILY_LIMIT_DETAIL,
            )


def get_daily_download_quota(request: Request) -> tuple[int, int, int]:
    """Return (limit_per_day, remaining_today, reset_seconds) for the caller's IP."""
    settings = get_settings()
    daily_limit = settings.rate_limit_download_per_day
    if not settings.rate_limit_enabled or daily_limit <= 0:
        return 0, 0, 0
    client_ip = get_client_ip(request)
    remaining, reset_sec = daily_download_limiter.peek_remaining(
        f"download_day:{client_ip}", daily_limit
    )
    return daily_limit, remaining, reset_sec
