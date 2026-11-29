"""In-memory sliding-window rate limiter.

Good for a single instance (Render free/starter). With several instances each keeps its own counters, so move this
to Redis (or a DB table) before scaling out. Account-level keys (per email) are the real brute-force protection; IP
keys are best-effort because X-Forwarded-For can be spoofed by a client.
"""
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

_lock = threading.Lock()
_hits: dict[str, deque] = {}
_LONGEST_WINDOW = 3600


def hit(key: str, limit: int, window: int, detail: str = "Too many requests. Please slow down.") -> None:
    now = time.monotonic()
    with _lock:
        dq = _hits.setdefault(key, deque())
        while dq and now - dq[0] > window:
            dq.popleft()
        if len(dq) >= limit:
            retry = int(window - (now - dq[0])) + 1
            raise HTTPException(429, detail, headers={"Retry-After": str(retry)})
        dq.append(now)
        if len(_hits) > 20000:  # bound memory under a key-spraying attack
            for k in [k for k, v in _hits.items() if not v or now - v[-1] > _LONGEST_WINDOW]:
                _hits.pop(k, None)


def reset() -> None:
    with _lock:
        _hits.clear()


def client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()[:45]
    return request.client.host if request.client else "unknown"
