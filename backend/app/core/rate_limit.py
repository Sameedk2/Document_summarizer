"""Rate limiting abstraction with an in-process sliding-window implementation."""

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    allowed: bool
    retry_after_seconds: float = 0.0


class RateLimiter(Protocol):
    """Interface so a Redis-backed limiter can replace the in-memory one."""

    def check(self, key: str) -> RateLimitResult: ...


class InMemorySlidingWindowLimiter:
    """Per-key sliding window. State is per-process, so limits are not shared
    across workers or replicas (see README for the Redis upgrade path)."""

    def __init__(
        self,
        limit: int,
        window_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> RateLimitResult:
        now = self._clock()
        cutoff = now - self._window
        with self._lock:
            hits = self._hits[key]
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= self._limit:
                return RateLimitResult(False, max(hits[0] + self._window - now, 0.0))
            hits.append(now)
            return RateLimitResult(True)
