from __future__ import annotations

import time
from collections import defaultdict
from typing import Protocol


class RateLimiterProtocol(Protocol):
    """Interface for rate limiting implementations (NFR-9)."""

    def allow(self, key: str) -> bool:
        ...

    def reset(self) -> None:
        ...


class RateLimiter:
    """Fixed-window in-memory rate limiter for auth throttling (FR-20, NFR-9).

    Deterministic and resettable so tests can exercise the 429 path without
    cross-test state leakage. Production deployments behind a reverse proxy
    should key on the forwarded client address.
    """

    def __init__(self, max_calls: int, window_seconds: float) -> None:
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        recent = [timestamp for timestamp in self._hits[key] if now - timestamp < self.window_seconds]
        if len(recent) >= self.max_calls:
            self._hits[key] = recent
            return False
        recent.append(now)
        self._hits[key] = recent
        return True

    def reset(self) -> None:
        self._hits.clear()
