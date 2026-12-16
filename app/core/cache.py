from time import monotonic
from typing import Any


class TTLCache:
    def __init__(self, default_ttl: float = 30.0) -> None:
        self._default_ttl = default_ttl
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> tuple[bool, Any]:
        entry = self._store.get(key)
        if entry is None:
            return False, None
        expires_at, value = entry
        if monotonic() >= expires_at:
            self._store.pop(key, None)
            return False, None
        return True, value

    def set(self, key: str, value: Any, ttl: float | None = None) -> None:
        actual_ttl = self._default_ttl if ttl is None else ttl
        self._store[key] = (monotonic() + actual_ttl, value)

    def invalidate_prefix(self, prefix: str) -> None:
        keys_to_delete = [k for k in self._store if k.startswith(prefix)]
        for key in keys_to_delete:
            self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()


cultivars_cache = TTLCache(default_ttl=30.0)