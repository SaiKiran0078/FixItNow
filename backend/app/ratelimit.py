from __future__ import annotations

import time
from collections.abc import Callable

from .errors import rate_limited as too_many


class RateLimiter:
    """At most `max` hits per key per window. State is in memory, which is fine for one server process."""

    def __init__(self, window_seconds: float = 15 * 60, max: int = 20, now: Callable[[], float] = time.monotonic):
        self.window, self.max, self.now = window_seconds, max, now
        self.hits: dict[str, list[float]] = {}  # key -> [count, reset_at]

    def check(self, key: str) -> None:
        t = self.now()
        entry = self.hits.get(key)
        if entry is None or entry[1] <= t:
            self.hits[key] = [1, t + self.window]
        else:
            entry[0] += 1
            if entry[0] > self.max:
                raise too_many()
        if len(self.hits) > 5000:  # forget expired entries
            self.hits = {k: v for k, v in self.hits.items() if v[1] > t}
