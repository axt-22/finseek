"""
Rate-limited HTTP fetching.

RateLimiter enforces a minimum delay between requests to the same domain,
tracked per-domain so different domains can be hit concurrently by
different threads while a single domain is never hammered.
"""
import threading
import time
from urllib.parse import urlparse

import requests

from logger_config import get_logger

logger = get_logger(__name__)


class RateLimiter:
    def __init__(self, min_interval_seconds: float):
        self.min_interval = min_interval_seconds
        self._last_request = {}
        self._lock = threading.Lock()

    def wait_if_needed(self, domain: str):
        """Block the calling thread until enough time has passed since the
        last request to this domain."""
        while True:
            with self._lock:
                now = time.monotonic()
                last = self._last_request.get(domain)
                if last is None or (now - last) >= self.min_interval:
                    self._last_request[domain] = now
                    return
                sleep_for = self.min_interval - (now - last)
            time.sleep(sleep_for)


class Fetcher:
    def __init__(self, user_agent: str, timeout: int, rate_limiter: RateLimiter, max_retries: int = 2):
        self.timeout = timeout
        self.rate_limiter = rate_limiter
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})

    def fetch(self, url: str) -> str | None:
        """Fetch a URL respecting the rate limiter. Returns HTML text, or
        None on failure."""
        domain = urlparse(url).netloc.lower()

        for attempt in range(1, self.max_retries + 2):
            self.rate_limiter.wait_if_needed(domain)
            try:
                resp = self.session.get(url, timeout=self.timeout)
                if resp.status_code == 200:
                    content_type = resp.headers.get("Content-Type", "")
                    if "html" not in content_type and content_type != "":
                        logger.info("Skipping non-HTML content at %s (%s)", url, content_type)
                        return None
                    return resp.text
                elif resp.status_code in (429, 503):
                    logger.warning("Got %s from %s, backing off (attempt %d)", resp.status_code, url, attempt)
                    time.sleep(self.rate_limiter.min_interval * attempt)
                    continue
                else:
                    logger.info("Non-200 status %s for %s", resp.status_code, url)
                    return None
            except requests.RequestException as e:
                logger.warning("Request failed for %s (attempt %d): %s", url, attempt, e)
                if attempt <= self.max_retries:
                    time.sleep(1.0 * attempt)
                    continue
                return None
        return None
