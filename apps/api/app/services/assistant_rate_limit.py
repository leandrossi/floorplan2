from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from threading import Lock


@dataclass
class InMemoryRateLimiter:
    limit_per_hour: int
    _events: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    _lock: Lock = field(default_factory=Lock)

    def allow(self, key: str) -> bool:
        now = time.time()
        window_start = now - 3600
        with self._lock:
            events = [stamp for stamp in self._events[key] if stamp >= window_start]
            if len(events) >= self.limit_per_hour:
                self._events[key] = events
                return False
            events.append(now)
            self._events[key] = events
            return True
