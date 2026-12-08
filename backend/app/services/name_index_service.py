import time
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock

from sqlalchemy.orm import Session

from app.guardrails.name_guard import NameIndex, build_name_index
from app.repositories import employees

_CACHE_TTL_SECONDS = 300.0


@dataclass(frozen=True, slots=True)
class _CachedIndex:
    value: NameIndex
    created_at: float


class NameIndexCache:
    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        ttl_seconds: float = _CACHE_TTL_SECONDS,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("Name-index cache TTL must be positive.")
        self._clock = clock
        self._ttl_seconds = ttl_seconds
        self._lock = Lock()
        self._cached: _CachedIndex | None = None

    def get(self, db: Session) -> NameIndex:
        now = self._clock()
        with self._lock:
            if self._cached is not None and now - self._cached.created_at < self._ttl_seconds:
                return self._cached.value
            rows: list[employees.NameRow] = employees.list_name_tokens(db)
            # NameRow carries the internal employee-code/email tokens as well as names.
            value = build_name_index(rows)
            self._cached = _CachedIndex(value=value, created_at=now)
            return value

    def clear(self) -> None:
        with self._lock:
            self._cached = None


_name_index_cache = NameIndexCache()


def get_name_index(db: Session) -> NameIndex:
    return _name_index_cache.get(db)
