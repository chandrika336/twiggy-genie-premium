"""In-memory sliding-window limit (per process, resets on restart)."""
import time
from collections import deque

from . import config, guardrails as g

_hits: dict[str, deque] = {}


def check_eval_token(client: str) -> None:
    now = time.monotonic()
    for key in list(_hits):
        while _hits[key] and _hits[key][0] <= now - 60:
            _hits[key].popleft()
        if not _hits[key]:
            del _hits[key]
    # The total cap still holds if someone fakes a new client address on every request.
    limits = ((f"client:{client}", config.EVAL_TOKEN_PER_MINUTE), ("total", config.EVAL_TOKEN_TOTAL_PER_MINUTE))
    if any(len(_hits.get(key, ())) >= limit for key, limit in limits):
        raise g.CommerceError("RATE_LIMITED", "Too many test tokens requested. Wait a minute and retry.", 429)
    for key, _ in limits:
        _hits.setdefault(key, deque()).append(now)
