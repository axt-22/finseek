import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from indexing.query_cache import LRUQueryCache


def test_miss_then_hit():
    cache = LRUQueryCache(maxsize=10)
    assert cache.get("tesla", 10) is None
    cache.put("tesla", 10, [{"article_id": 1}])
    assert cache.get("tesla", 10) == [{"article_id": 1}]


def test_stats_track_hits_and_misses():
    cache = LRUQueryCache(maxsize=10)
    cache.get("tesla", 10)          # miss
    cache.put("tesla", 10, [])
    cache.get("tesla", 10)          # hit
    cache.get("tesla", 10)          # hit
    cache.get("fed", 10)            # miss

    stats = cache.stats()
    assert stats["hits"] == 2
    assert stats["misses"] == 2
    assert stats["hit_rate"] == 0.5
    assert stats["size"] == 1


def test_query_key_is_case_and_whitespace_insensitive():
    cache = LRUQueryCache(maxsize=10)
    cache.put("Tesla Earnings", 10, [{"article_id": 1}])
    assert cache.get("  tesla earnings  ", 10) == [{"article_id": 1}]


def test_different_top_k_is_a_different_cache_entry():
    cache = LRUQueryCache(maxsize=10)
    cache.put("tesla", 5, [{"article_id": 1}])
    assert cache.get("tesla", 10) is None
    assert cache.get("tesla", 5) == [{"article_id": 1}]


def test_lru_eviction_drops_least_recently_used():
    cache = LRUQueryCache(maxsize=2)
    cache.put("a", 10, ["a"])
    cache.put("b", 10, ["b"])
    cache.put("c", 10, ["c"])  # evicts "a" (never re-accessed, least recently used)

    assert cache.get("a", 10) is None
    assert cache.get("b", 10) == ["b"]
    assert cache.get("c", 10) == ["c"]


def test_get_refreshes_recency_so_it_survives_eviction():
    cache = LRUQueryCache(maxsize=2)
    cache.put("a", 10, ["a"])
    cache.put("b", 10, ["b"])
    cache.get("a", 10)          # "a" is now more recently used than "b"
    cache.put("c", 10, ["c"])  # should evict "b", not "a"

    assert cache.get("b", 10) is None
    assert cache.get("a", 10) == ["a"]
    assert cache.get("c", 10) == ["c"]


def test_clear_empties_entries_but_keeps_cumulative_stats():
    cache = LRUQueryCache(maxsize=10)
    cache.put("tesla", 10, ["x"])
    cache.get("tesla", 10)  # hit

    cache.clear()

    assert cache.get("tesla", 10) is None  # entry is gone
    stats = cache.stats()
    assert stats["size"] == 0
    assert stats["hits"] == 1   # from before the clear
    assert stats["misses"] == 1  # the get() right after clear() counted as a miss


def test_concurrent_access_does_not_raise_or_corrupt_state():
    import threading

    cache = LRUQueryCache(maxsize=50)
    errors = []

    def worker(i):
        try:
            for _ in range(50):
                cache.put(f"query-{i}", 10, [i])
                cache.get(f"query-{i}", 10)
        except Exception as e:  # pragma: no cover - failure path
            errors.append(e)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    stats = cache.stats()
    assert stats["size"] <= 50
