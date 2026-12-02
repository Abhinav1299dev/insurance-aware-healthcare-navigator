"""Failed-login throttling (brute-force protection).

A sliding window of recent failures is kept per account+IP and per IP:
  * account+IP: after `max_failures` failures, that pair is blocked;
  * IP alone:   after `ip_factor * max_failures` failures across any accounts,
                the IP is blocked (password spraying).
A successful login clears the account+IP history.

State is in process memory, which is correct for the single-process
deployment this project ships (one uvicorn worker). Running several workers
or replicas needs a shared store such as Redis behind the same interface."""

from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque


class FailureLimiter:
    def __init__(self, max_failures: int = 5, window_s: float = 900, ip_factor: int = 4, clock=time.monotonic):
        self.max_failures = max_failures
        self.window_s = window_s
        self.ip_max = max_failures * ip_factor
        self._clock = clock
        self._lock = threading.Lock()
        self._fails: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque[float]:
        q = self._fails[key]
        while q and now - q[0] >= self.window_s:
            q.popleft()
        return q

    def retry_after(self, ip: str, account: str) -> int | None:
        """Seconds until a login attempt is allowed again, or None if allowed now."""
        now = self._clock()
        with self._lock:
            waits = []
            for key, limit in ((f"acct:{account}|{ip}", self.max_failures), (f"ip:{ip}", self.ip_max)):
                q = self._prune(key, now)
                if len(q) >= limit:
                    waits.append(q[len(q) - limit] + self.window_s - now)
            return max(1, math.ceil(max(waits))) if waits else None

    def fail(self, ip: str, account: str) -> None:
        now = self._clock()
        with self._lock:
            self._fails[f"acct:{account}|{ip}"].append(now)
            self._fails[f"ip:{ip}"].append(now)

    def succeed(self, ip: str, account: str) -> None:
        with self._lock:
            self._fails.pop(f"acct:{account}|{ip}", None)

    def clear(self) -> None:
        with self._lock:
            self._fails.clear()
