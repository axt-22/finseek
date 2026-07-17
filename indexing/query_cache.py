"""
Phase 4: LRU cache for search results.

A hand-rolled OrderedDict-based LRU (rather than functools.lru_cache)
so it can be inspected -- size, hits, misses, hit rate -- and cleared
on demand, which the API needs to expose on /health and to invalidate
when new articles get indexed.
"""
import threading
from collections import OrderedDict


class LRUQueryCache:
    def __init__(self, maxsize: int = 256):
        self.maxsize = maxsize
        self._store: "OrderedDict[tuple[str, int], list[dict]]" = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    @staticmethod
    def _key(query_text: str, top_k: int) -> tuple[str, int]:
        return (query_text.strip().lower(), top_k)

    def get(self, query_text: str, top_k: int):
        """Returns the cached result list, or None on a miss. A hit
        moves the entry to the most-recently-used end."""
        key = self._key(query_text, top_k)
        with self._lock:
            if key not in self._store:
                self.misses += 1
                return None
            self._store.move_to_end(key)
            self.hits += 1
            return self._store[key]

    def put(self, query_text: str, top_k: int, results: list[dict]):
        key = self._key(query_text, top_k)
        with self._lock:
            self._store[key] = results
            self._store.move_to_end(key)
            if len(self._store) > self.maxsize:
                self._store.popitem(last=False)  # evict least-recently-used

    def clear(self):
        """Drop all cached entries (e.g. because new articles were
        indexed and cached rankings may now be stale). Hit/miss
        counters are left alone -- they describe this process's
        lifetime, not just the current cache contents."""
        with self._lock:
            self._store.clear()

    def stats(self) -> dict:
        with self._lock:
            total = self.hits + self.misses
            return {
                "size": len(self._store),
                "maxsize": self.maxsize,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": round(self.hits / total, 4) if total else 0.0,
            }
