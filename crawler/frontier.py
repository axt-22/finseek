"""
URL frontier: a thread-safe BFS queue of URLs waiting to be crawled.

- BFS ordering: implemented with collections.deque, popped from the left,
  appended to the right (FIFO -> level-by-level / breadth-first traversal).
- Visited/seen set: prevents the same URL from being queued twice.
- Domain restriction: only URLs on allowed domains are ever added.
"""
import threading
from collections import deque
from urllib.parse import urlparse


def _domain_allowed(url: str, allowed_domains) -> bool:
    netloc = urlparse(url).netloc.lower()
    netloc = netloc.split(":")[0]  # strip port if present
    return any(netloc == d or netloc.endswith("." + d) for d in allowed_domains)


class URLFrontier:
    def __init__(self, allowed_domains):
        self.allowed_domains = allowed_domains
        self._queue = deque()
        self._seen = set()
        self._lock = threading.Lock()

    def add_url(self, url: str) -> bool:
        """Add a URL to the frontier if it's on an allowed domain and not
        already seen. Returns True if it was actually added."""
        if not url:
            return False
        if not _domain_allowed(url, self.allowed_domains):
            return False
        with self._lock:
            if url in self._seen:
                return False
            self._seen.add(url)
            self._queue.append(url)
            return True

    def add_urls(self, urls) -> int:
        return sum(1 for u in urls if self.add_url(u))

    def get_url(self):
        """Pop the next URL in BFS order, or None if the frontier is empty."""
        with self._lock:
            if not self._queue:
                return None
            return self._queue.popleft()

    def is_empty(self) -> bool:
        with self._lock:
            return len(self._queue) == 0

    def size(self) -> int:
        with self._lock:
            return len(self._queue)

    def seen_count(self) -> int:
        with self._lock:
            return len(self._seen)
