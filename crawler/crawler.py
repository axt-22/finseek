"""
CrawlerManager: orchestrates a multithreaded BFS crawl.

Pipeline per URL: Crawler -> Fetcher -> [Link Discovery] -> Parser -> Storage.

Each worker thread:
  1. Pops a URL off the frontier.
  2. Skips it if already visited (persisted in Storage), it's classified
     as a navigation/utility page (Phase 5), or robots.txt disallows it.
  3. Fetches the page (rate-limited per domain) - the Fetcher stage.
  4. Classifies the page as an article or a category/index page (Phase 5
     link-discovery stage). Category pages are never parsed as articles.
  5. For article pages: picks the right parser for the URL's domain,
     parses it into a structured article - the Parser stage - and
     persists it via Storage only if title/date/body all came back
     populated (if it passes the boilerplate filter too).
  6. Extracts outbound links and enqueues the ones worth following: from
     a category page, links that look like articles; from an article
     page, only links that look like category/section pages (never
     navigation/utility ones, and - see _select_outbound_links - not
     further articles, to keep the frontier's growth bounded).

A shared counter + threading.Event enforce the MAX_PAGES cap across all
threads.
"""
import threading

from crawler.fetcher import Fetcher, RateLimiter
from crawler.frontier import URLFrontier
from crawler.parsers import get_parser
from crawler.robots import RobotsChecker
from crawler.url_classifier import ARTICLE, CATEGORY, IGNORE, classify_url
from indexing.index_builder import IndexBuilder
from logger_config import get_logger
from storage.base_storage import BaseStorage

logger = get_logger(__name__)

# Defensive cap on how many links a single page can add to the frontier,
# applied after classification/filtering. The main fix against unbounded
# growth is the article-page policy below (dropping article->article
# links entirely); this cap is just a backstop against any one page -
# category or article - returning a pathologically large link list (a
# sitemap-like page, a markup glitch, ...) and spiking the frontier in
# one shot. Generous enough that no normal category page's article list
# should ever hit it.
MAX_OUTBOUND_LINKS_PER_PAGE = 150


class CrawlerManager:
    def __init__(self, seed_urls, allowed_domains, storage: BaseStorage,
                 max_pages: int, num_threads: int, request_timeout: int,
                 rate_limit_seconds: float, max_retries: int, user_agent: str,
                 min_body_length: int):
        self.frontier = URLFrontier(allowed_domains)
        self.storage = storage
        self.max_pages = max_pages
        self.num_threads = num_threads
        self.min_body_length = min_body_length

        self.rate_limiter = RateLimiter(rate_limit_seconds)
        self.fetcher = Fetcher(user_agent, request_timeout, self.rate_limiter, max_retries)
        self.robots = RobotsChecker(user_agent, request_timeout)
        # Phase 4: each stored article is indexed immediately (posting
        # lists updated in place) instead of leaving the whole corpus to
        # be reindexed later by build_index.py.
        self.index_builder = IndexBuilder(storage)

        self._pages_crawled = 0
        self._counter_lock = threading.Lock()
        self._stop_event = threading.Event()

        self.stats = {"stored": 0, "duplicate": 0, "skipped_robots": 0,
                      "skipped_incomplete": 0, "skipped_ignored": 0,
                      "category_pages": 0, "fetch_failed": 0, "indexed": 0}
        self._stats_lock = threading.Lock()

        for url in seed_urls:
            self.frontier.add_url(url)

    def _bump_stat(self, key):
        with self._stats_lock:
            self.stats[key] += 1

    def _reserve_page_slot(self) -> bool:
        """Atomically check-and-increment the page counter. Returns False
        once max_pages has been reached, signalling workers to stop."""
        with self._counter_lock:
            if self._pages_crawled >= self.max_pages:
                self._stop_event.set()
                return False
            self._pages_crawled += 1
            return True

    def _is_complete_article(self, article: dict) -> bool:
        """Phase 5 storage gate: only store pages that actually parsed
        into all three required fields, not just a body long enough to
        not be boilerplate. This also acts as a safety net for any page
        the link-discovery stage misclassified as an article - a
        category page run through a parser will almost always come back
        missing a publication date, so it's filtered out here instead of
        depending on classification being perfect."""
        return bool(article["title"]) and bool(article["publication_date"]) \
            and bool(article["body_text"]) and len(article["body_text"]) >= self.min_body_length

    def _select_outbound_links(self, source_url: str, source_page_type: str, links) -> list:
        """Filter discovered links before they're added to the frontier.

        - Links classified IGNORE (nav, search, login/profile, tags,
          quote/ticker pages, ...) are never enqueued, from any page.
        - From a CATEGORY page, only ARTICLE-looking links are enqueued -
          category pages are the crawler's systematic article-discovery
          mechanism, so this is unchanged.
        - From an ARTICLE page, ARTICLE-looking links are now dropped
          entirely; only CATEGORY links are kept. Article pages are meant
          to be parsed and stored, not treated as another discovery
          source: modern article pages routinely carry hundreds of
          "related stories" / "trending" / recirculation links to OTHER
          articles, and since each of those articles carries its own such
          module, following them recursively made the frontier grow
          explosively (a single article page could enqueue 200+ new
          URLs). Category pages already discover articles systematically
          and exhaustively, so this coverage isn't lost - it just isn't
          duplicated via a second, unbounded path. CATEGORY links from an
          article page (e.g. a byline link back to a section front) are
          still kept, since there are only ever a handful of them per
          page and they can surface a section not in the seed list.

        Logs how many links were discovered and how the link-discovery
        stage classified them, so a source that stops yielding new
        articles (e.g. because its markup or URL scheme changed) shows up
        directly in the logs instead of just quietly going stale.
        """
        article_count = 0
        category_count = 0
        ignore_count = 0
        selected = []

        for link in links:
            link_type = classify_url(link)
            if link_type == ARTICLE:
                article_count += 1
            elif link_type == CATEGORY:
                category_count += 1
            else:
                ignore_count += 1

            if link_type == IGNORE:
                continue
            if source_page_type == CATEGORY and link_type != ARTICLE:
                continue
            if source_page_type == ARTICLE and link_type != CATEGORY:
                continue
            selected.append(link)

        if len(selected) > MAX_OUTBOUND_LINKS_PER_PAGE:
            logger.warning(
                "Capping outbound links from %s at %d (had %d after filtering)",
                source_url, MAX_OUTBOUND_LINKS_PER_PAGE, len(selected),
            )
            selected = selected[:MAX_OUTBOUND_LINKS_PER_PAGE]

        logger.info(
            "Link discovery on %s (%s page): %d links discovered "
            "(%d article, %d category, %d ignored) -> %d enqueued",
            source_url, source_page_type, len(links),
            article_count, category_count, ignore_count, len(selected),
        )

        if source_page_type == CATEGORY and article_count == 0:
            if len(links) == 0:
                reason = ("no <a> links were found on the page at all - the parser's "
                          "extract_links() returned nothing, which usually means the "
                          "article feed isn't present in the HTML this Fetcher receives "
                          "(e.g. it's injected client-side and needs JS rendering)")
            else:
                reason = (f"{len(links)} links were found but none matched an ARTICLE "
                          f"URL pattern for this domain - the site's article URL "
                          f"structure may have changed; check DOMAIN_ARTICLE_PATTERNS "
                          f"in crawler/url_classifier.py for this domain")
            logger.warning("0 article links extracted from category page %s: %s", source_url, reason)

        return selected

    def _process_url(self, url: str):
        if self.storage.is_visited(url):
            return

        page_type = classify_url(url)
        if page_type == IGNORE:
            logger.info("Ignoring navigation/utility URL %s", url)
            self.storage.mark_visited(url, status="ignored")
            self._bump_stat("skipped_ignored")
            return

        if not self.robots.can_fetch(url):
            logger.info("robots.txt disallows %s", url)
            self.storage.mark_visited(url, status="skipped")
            self._bump_stat("skipped_robots")
            return

        html = self.fetcher.fetch(url)
        if html is None:
            self.storage.mark_visited(url, status="error")
            self._bump_stat("fetch_failed")
            return

        parser = get_parser(url)

        if page_type == ARTICLE:
            article = parser.parse(url, html)

            if not self._is_complete_article(article):
                logger.info("Incomplete parse (missing title/date/body) for %s", url)
                self.storage.mark_visited(url, status="skipped")
                self._bump_stat("skipped_incomplete")
            else:
                inserted = self.storage.save_article(
                    url=article["url"],
                    title=article["title"],
                    source=article["source"],
                    publication_date=article["publication_date"],
                    body_text=article["body_text"],
                )
                self.storage.mark_visited(url, status="stored" if inserted else "skipped")
                self._bump_stat("stored" if inserted else "duplicate")

                if inserted:
                    article_id = self.storage.get_article_id_by_url(url)
                    self.index_builder.index_article(article_id, article["title"], article["body_text"])
                    self._bump_stat("indexed")
        else:
            # CATEGORY page: fetched only for link discovery, never
            # parsed or stored as an article.
            self.storage.mark_visited(url, status="category")
            self._bump_stat("category_pages")

        new_links = parser.extract_links(url, html)
        outbound_links = self._select_outbound_links(url, page_type, new_links)
        self.frontier.add_urls(outbound_links)

    def _worker(self):
        while not self._stop_event.is_set():
            if not self._reserve_page_slot():
                break
            url = self.frontier.get_url()
            if url is None:
                # Nothing available right now; release the slot we reserved
                # and check whether the crawl is effectively finished.
                with self._counter_lock:
                    self._pages_crawled -= 1
                if self.frontier.is_empty():
                    break
                continue
            try:
                self._process_url(url)
            except Exception as e:
                logger.exception("Unexpected error processing %s: %s", url, e)
                self.storage.mark_visited(url, status="error")

    def run(self):
        logger.info("Starting crawl with %d threads, max_pages=%d", self.num_threads, self.max_pages)
        threads = [threading.Thread(target=self._worker, name=f"crawler-{i}", daemon=True)
                   for i in range(self.num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        logger.info("Crawl finished. Stats: %s", self.stats)
        return self.stats
