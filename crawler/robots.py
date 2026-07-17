"""
robots.txt compliance.

Caches one urllib.robotparser.RobotFileParser per domain so we only fetch
each site's robots.txt once, then reuse it for every subsequent URL on that
domain.
"""
import threading
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

from logger_config import get_logger

logger = get_logger(__name__)


class RobotsChecker:
    def __init__(self, user_agent: str, timeout: int = 10):
        self.user_agent = user_agent
        self.timeout = timeout
        self._cache = {}
        self._lock = threading.Lock()

    def _fetch_robots_txt(self, robots_url: str):
        """Fetch robots.txt ourselves instead of calling RobotFileParser.read()
        directly.

        read() fetches the file via urllib.request.urlopen(), which sends
        Python's default "Python-urllib/x.y" User-Agent and has no
        timeout - regardless of the user_agent/timeout this class was
        configured with. Real news sites' bot-mitigation (Cloudflare,
        Akamai, PerimeterX, ...) reliably 403s that default signature.
        Per the robots.txt spec (and RobotFileParser's own handling), a
        401/403 on robots.txt itself means "disallow everything" - so
        that single blocked request silently took down crawling of the
        *entire* domain, even though the site's real robots.txt allows
        it. Fetching with our own configured User-Agent (the same one
        used for every other request) avoids that false block, and lets
        us actually enforce the timeout.
        """
        rp = RobotFileParser()
        rp.set_url(robots_url)

        resp = requests.get(robots_url, timeout=self.timeout,
                             headers={"User-Agent": self.user_agent})

        if resp.status_code in (401, 403):
            logger.warning("robots.txt at %s returned %s; treating as disallow-all per spec",
                            robots_url, resp.status_code)
            rp.disallow_all = True
        elif 400 <= resp.status_code < 500:
            # No robots.txt published (404 etc.) - nothing is restricted.
            rp.allow_all = True
        elif resp.status_code == 200:
            rp.parse(resp.text.splitlines())
        else:
            # 5xx or anything unexpected: don't let a server hiccup
            # block a whole domain for the rest of the crawl.
            rp.allow_all = True

        return rp

    def _get_parser(self, domain_root: str) -> RobotFileParser:
        with self._lock:
            if domain_root in self._cache:
                return self._cache[domain_root]

        robots_url = domain_root.rstrip("/") + "/robots.txt"
        try:
            rp = self._fetch_robots_txt(robots_url)
        except Exception as e:
            # If robots.txt can't be fetched/parsed, default to permissive
            # (this mirrors standard crawler behaviour: missing robots.txt
            # means "no restrictions specified").
            logger.warning("Could not read robots.txt at %s (%s); allowing by default", robots_url, e)
            rp = None

        with self._lock:
            self._cache[domain_root] = rp
        return rp

    def can_fetch(self, url: str) -> bool:
        parsed = urlparse(url)
        domain_root = f"{parsed.scheme}://{parsed.netloc}"
        rp = self._get_parser(domain_root)
        if rp is None:
            return True
        try:
            return rp.can_fetch(self.user_agent, url)
        except Exception:
            return True
