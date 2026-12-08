from __future__ import annotations

from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime
from threading import Lock


class HistoryStore:
    def __init__(
        self,
        max_messages: int,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if max_messages < 1:
            raise ValueError("History size must be positive.")
        self._max_messages = max_messages
        self._clock = clock or (lambda: datetime.now(UTC))
        self._lock = Lock()
        self._messages: dict[int, deque[str]] = {}
        self._expires_at: dict[int, datetime] = {}
        self._session_by_token_hash: dict[str, int] = {}

    def register_session(self, session_id: int, token_hash: str, expires_at: datetime) -> None:
        with self._lock:
            now = self._clock()
            self._purge_expired_locked(now)
            if expires_at <= now:
                self._clear_locked(session_id)
                return
            previous_session = self._session_by_token_hash.get(token_hash)
            if previous_session is not None and previous_session != session_id:
                self._clear_locked(previous_session)
            self._expires_at[session_id] = expires_at
            self._session_by_token_hash[token_hash] = session_id

    def get(self, session_id: int) -> list[str]:
        now = self._clock()
        with self._lock:
            self._purge_expired_locked(now)
            if self._is_expired_locked(session_id, now):
                self._clear_locked(session_id)
                return []
            messages = self._messages.get(session_id)
            return list(messages) if messages is not None else []

    def append(self, session_id: int, message: str) -> bool:
        now = self._clock()
        with self._lock:
            self._purge_expired_locked(now)
            if self._is_expired_locked(session_id, now):
                self._clear_locked(session_id)
                return False
            messages = self._messages.setdefault(session_id, deque(maxlen=self._max_messages))
            messages.append(message)
            return True

    def clear(self, session_id: int) -> None:
        with self._lock:
            self._clear_locked(session_id)

    def clear_token_hash(self, token_hash: str) -> None:
        with self._lock:
            self._purge_expired_locked(self._clock())
            session_id = self._session_by_token_hash.pop(token_hash, None)
            if session_id is not None:
                self._clear_locked(session_id)

    def _is_expired_locked(self, session_id: int, now: datetime) -> bool:
        expires_at = self._expires_at.get(session_id)
        return expires_at is not None and expires_at <= now

    def _purge_expired_locked(self, now: datetime) -> None:
        expired = [
            session_id for session_id, expires_at in self._expires_at.items() if expires_at <= now
        ]
        for session_id in expired:
            self._clear_locked(session_id)

    def _clear_locked(self, session_id: int) -> None:
        self._messages.pop(session_id, None)
        self._expires_at.pop(session_id, None)
        stale_hashes = [
            token_hash
            for token_hash, mapped_session_id in self._session_by_token_hash.items()
            if mapped_session_id == session_id
        ]
        for token_hash in stale_hashes:
            del self._session_by_token_hash[token_hash]
