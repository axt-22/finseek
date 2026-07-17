import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawler.fetcher import RateLimiter


def test_rate_limiter_enforces_minimum_gap():
    rl = RateLimiter(min_interval_seconds=0.3)

    start = time.monotonic()
    rl.wait_if_needed("example.com")
    rl.wait_if_needed("example.com")
    elapsed = time.monotonic() - start

    assert elapsed >= 0.3


def test_rate_limiter_is_independent_per_domain():
    rl = RateLimiter(min_interval_seconds=0.5)

    start = time.monotonic()
    rl.wait_if_needed("a.com")
    rl.wait_if_needed("b.com")
    elapsed = time.monotonic() - start

    # Different domains shouldn't block each other.
    assert elapsed < 0.5
