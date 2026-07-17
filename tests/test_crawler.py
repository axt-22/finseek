"""
Integration test for the Phase 4 wiring: after CrawlerManager stores a
newly-fetched article, it should already be searchable -- no separate
build_index.py run needed. Mocks the fetcher/robots so no real network
call happens; exercises the actual save_article -> get_article_id_by_url
-> index_article path CrawlerManager._process_url runs in production.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from crawler.crawler import CrawlerManager
from indexing.query_processor import QueryProcessor
from storage.sqlite_storage import SQLiteStorage

ARTICLE_HTML = """
<html>
<head>
  <meta property="og:title" content="Tesla earnings beat expectations">
  <meta property="article:published_time" content="2026-07-01T09:00:00Z">
</head>
<body>
  <article>
    <p>Tesla reported record quarterly earnings on Tuesday, beating Wall Street's expectations.</p>
    <p>The company cited strong vehicle deliveries and improved margins.</p>
  </article>
</body>
</html>
"""


def make_manager(storage):
    return CrawlerManager(
        seed_urls=["https://example.com/tesla-earnings"],
        allowed_domains=["example.com"],
        storage=storage,
        max_pages=5,
        num_threads=1,
        request_timeout=5,
        rate_limit_seconds=0.0,
        max_retries=1,
        user_agent="TestBot/1.0",
        min_body_length=20,
    )


def test_stored_article_is_immediately_searchable_without_build_index():
    tmp_dir = tempfile.mkdtemp()
    storage = SQLiteStorage(db_path=os.path.join(tmp_dir, "test.db"), schema_path=config.SCHEMA_PATH)
    manager = make_manager(storage)

    # No real network: the fetcher returns canned HTML, robots always allows.
    manager.fetcher.fetch = lambda url: ARTICLE_HTML
    manager.robots.can_fetch = lambda url: True

    manager._process_url("https://example.com/tesla-earnings")

    assert manager.stats["stored"] == 1
    assert manager.stats["indexed"] == 1
    assert storage.article_count() == 1
    assert storage.index_is_built() is True  # no build_index.py run happened

    results = QueryProcessor(storage).search("Tesla earnings")
    assert len(results) == 1
    assert results[0]["title"] == "Tesla earnings beat expectations"
    storage.close()


def test_duplicate_url_is_not_reindexed():
    tmp_dir = tempfile.mkdtemp()
    storage = SQLiteStorage(db_path=os.path.join(tmp_dir, "test.db"), schema_path=config.SCHEMA_PATH)
    manager = make_manager(storage)
    manager.fetcher.fetch = lambda url: ARTICLE_HTML
    manager.robots.can_fetch = lambda url: True

    manager._process_url("https://example.com/tesla-earnings")
    # is_visited() now true, so a second pass over the same URL short-circuits
    # before fetch/index -- confirms indexing doesn't double-count on revisits.
    manager._process_url("https://example.com/tesla-earnings")

    assert manager.stats["stored"] == 1
    assert manager.stats["indexed"] == 1
    assert storage.article_count() == 1
    storage.close()
