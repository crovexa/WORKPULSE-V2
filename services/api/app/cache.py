"""Simple in-memory TTL cache for expensive read endpoints.

TiDB serverless does a TLS handshake per request (~seconds). This cache serves
recent results instantly and refreshes in the background, so dashboards feel
real-time instead of lagging. Per-process; safe for a single backend instance.
"""
import threading
import time
from functools import wraps

_lock = threading.Lock()
_store: dict[str, tuple[float, object]] = {}


def cached(ttl: float = 8.0):
    """Decorator: cache a function's return value for `ttl` seconds."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            key = f"{fn.__module__}.{fn.__name__}:{args}:{sorted(kwargs.items())}"
            now = time.time()
            with _lock:
                hit = _store.get(key)
            if hit and now - hit[0] < ttl:
                return hit[1]
            val = fn(*args, **kwargs)
            with _lock:
                _store[key] = (now, val)
            return val
        return wrapper
    return deco


def clear():
    with _lock:
        _store.clear()