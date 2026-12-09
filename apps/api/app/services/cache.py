"""Lightweight bounded in-memory TTL cache."""

import time
from typing import Any


class TTLCache:
    """Simple bounded TTL cache keyed by string."""

    def __init__(self, max_entries: int = 256) -> None:
        self._max_entries = max_entries
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        """Return cached value if present and unexpired, else None."""
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        """Store a value with the given TTL in seconds."""
        if len(self._store) >= self._max_entries and key not in self._store:
            oldest_key = next(iter(self._store))
            self._store.pop(oldest_key, None)
        self._store[key] = (time.monotonic() + ttl_seconds, value)

    def clear(self) -> None:
        """Remove all cached entries."""
        self._store.clear()
