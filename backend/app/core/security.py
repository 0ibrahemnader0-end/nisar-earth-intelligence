import asyncio
import time
from collections import defaultdict
from typing import Any, Callable
from fastapi import HTTPException, Request, status


class RateLimiter:
    """In-memory sliding window rate limiter."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._history: dict[str, list[float]] = defaultdict(list)
        self._lock = asyncio.Lock()

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request headers or client socket."""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # First IP in the comma-separated list
            return forwarded_for.split(",")[0].strip()
        if request.client and request.client.host:
            return request.client.host
        return "127.0.0.1"

    async def check(self, request: Request) -> None:
        """Verify client has not exceeded allowed rate limit."""
        client_ip = self._get_client_ip(request)
        now = time.time()
        cutoff = now - self.window_seconds

        async with self._lock:
            # Filter timestamps outside the window
            timestamps = [ts for ts in self._history[client_ip] if ts > cutoff]
            if len(timestamps) >= self.max_requests:
                retry_after = int(self.window_seconds - (now - timestamps[0])) + 1
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail={
                        "error": "Rate limit exceeded",
                        "code": "RATE_LIMIT_EXCEEDED",
                        "detail_en": f"Rate limit exceeded. Maximum {self.max_requests} requests per {self.window_seconds}s.",
                        "detail_ar": f"تم تجاوز الحد المسموح به للطلبات ({self.max_requests} طلب لكل {self.window_seconds} ثانية).",
                        "retry_after_seconds": max(1, retry_after),
                    },
                    headers={"Retry-After": str(max(1, retry_after))},
                )

            timestamps.append(now)
            self._history[client_ip] = timestamps


def rate_limit(max_requests: int = 60, window_seconds: int = 60) -> Callable[[Request], Any]:
    """Dependency factory returning a rate limiting checker."""
    limiter = RateLimiter(max_requests=max_requests, window_seconds=window_seconds)

    async def dependency(request: Request) -> None:
        await limiter.check(request)

    return dependency


# Standard pre-configured rate limit dependencies
rate_limit_general = rate_limit(max_requests=60, window_seconds=60)
rate_limit_geocode = rate_limit(max_requests=10, window_seconds=60)
rate_limit_jobs = rate_limit(max_requests=5, window_seconds=60)
