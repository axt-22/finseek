"""
Builds the inverted index (terms / posting_lists / document_stats).

Two modes:
  - build()             Phase 2: full rebuild. Clears the index and
                         re-indexes every article from scratch. Still
                         the right tool when tokenization/stemming
                         rules change, since old postings would be
                         stale under new preprocessing either way.
  - index_article() /
    build_incremental()  Phase 4: incremental. Adds one article (or
                         catches up every un-indexed article) by only
                         touching that article's own postings/term rows
                         -- no full-corpus rescan. This is what the
                         crawler calls as each article is stored, and
                         what build_index.py runs by default now.
"""
import time
from collections import Counter, defaultdict

import config
from indexing.preprocessor import preprocess
from logger_config import get_logger
from storage.base_storage import BaseStorage

logger = get_logger(__name__)


class IndexBuilder:
    def __init__(self, storage: BaseStorage, batch_size: int = config.INDEX_BUILD_BATCH_SIZE):
        self.storage = storage
        self.batch_size = batch_size

    def build(self) -> dict:
        start = time.monotonic()
        self.storage.clear_search_index()

        articles = self.storage.get_all_articles()
        if not articles:
            logger.warning("No articles in storage -- nothing to index")
            return {
                "articles_indexed": 0, "vocabulary_size": 0,
                "total_postings": 0, "elapsed_seconds": 0.0,
            }

        # term -> {article_id: term_frequency}
        postings: dict[str, dict[int, int]] = defaultdict(dict)
        # article_id -> (doc_length, unique_term_count)
        doc_stats: dict[int, tuple[int, int]] = {}

        for i, article in enumerate(articles, start=1):
            text = f"{article['title'] or ''}\n{article['body_text'] or ''}"
            tokens = preprocess(text)
            term_counts = Counter(tokens)
            doc_stats[article["id"]] = (len(tokens), len(term_counts))
            for term, count in term_counts.items():
                postings[term][article["id"]] = count

            if i % self.batch_size == 0:
                logger.info("Tokenized %d/%d articles", i, len(articles))

        logger.info(
            "Tokenization done: %d articles, %d unique terms. Writing index...",
            len(articles), len(postings),
        )

        total_postings = 0
        items = list(postings.items())
        for batch_start in range(0, len(items), self.batch_size):
            batch = items[batch_start:batch_start + self.batch_size]
            with self.storage.transaction():
                for term, article_counts in batch:
                    term_id = self.storage.insert_term(term, document_frequency=len(article_counts))
                    for article_id, term_frequency in article_counts.items():
                        self.storage.insert_posting(term_id, article_id, term_frequency)
                        total_postings += 1
            logger.info("Wrote %d/%d terms", min(batch_start + self.batch_size, len(items)), len(items))

        doc_stats_items = list(doc_stats.items())
        for batch_start in range(0, len(doc_stats_items), self.batch_size):
            batch = doc_stats_items[batch_start:batch_start + self.batch_size]
            with self.storage.transaction():
                for article_id, (doc_length, unique_term_count) in batch:
                    self.storage.insert_document_stats(article_id, doc_length, unique_term_count)

        elapsed = time.monotonic() - start
        stats = {
            "articles_indexed": len(articles),
            "vocabulary_size": len(postings),
            "total_postings": total_postings,
            "elapsed_seconds": round(elapsed, 3),
        }
        logger.info("Index build complete: %s", stats)
        return stats

    def index_article(self, article_id: int, title: str, body_text: str) -> dict:
        """Phase 4: add ONE article to the existing index -- 'update
        posting lists' rather than 'rebuild entire index'. Every other
        article's postings, term rows, and document_stats are left
        untouched, so this is O(this article's tokens), not O(corpus).

        Idempotent: if article_id already has document_stats (already
        indexed), this is a no-op. That makes it safe to call from both
        the crawler (as each article is stored) and a catch-up pass
        (build_incremental) without double-counting document frequencies.
        """
        if self.storage.get_document_length(article_id) is not None:
            return {"article_id": article_id, "status": "already_indexed", "tokens": 0, "unique_terms": 0}

        text = f"{title or ''}\n{body_text or ''}"
        tokens = preprocess(text)
        term_counts = Counter(tokens)

        # The whole write sequence below (term rows, postings, doc stats)
        # runs as one storage transaction: the write lock is held
        # continuously from the first write to the commit at the end of
        # the `with` block, so no other thread's write can interleave
        # with this article's still-open, uncommitted changes and trip
        # SQLite's single-writer lock (see storage/sqlite_storage.py).
        with self.storage.transaction():
            # Re-check inside the transaction: another thread could have
            # indexed this exact article_id between the check above and
            # here (not possible from the crawler today, since one
            # article_id is only ever handled by one worker, but cheap to
            # guard anyway).
            if self.storage.get_document_length(article_id) is not None:
                return {"article_id": article_id, "status": "already_indexed", "tokens": 0, "unique_terms": 0}

            # get_or_create_term_id + increment (rather than a separate
            # get_term_id/insert_term branch) so two crawler worker threads
            # racing on the same brand-new term can't both try to INSERT it --
            # see BaseStorage.get_or_create_term_id.
            for term, term_frequency in term_counts.items():
                term_id = self.storage.get_or_create_term_id(term)
                self.storage.increment_document_frequency(term_id, by=1)
                self.storage.insert_posting(term_id, article_id, term_frequency)

            self.storage.insert_document_stats(article_id, len(tokens), len(term_counts))

        return {
            "article_id": article_id,
            "status": "indexed",
            "tokens": len(tokens),
            "unique_terms": len(term_counts),
        }

    def build_incremental(self) -> dict:
        """Catch-up pass: index_article() every article that doesn't
        have document_stats yet, leaving already-indexed articles
        untouched. This is what build_index.py now runs by default --
        full build() is reserved for cases that genuinely need a clean
        rebuild (e.g. preprocessing/stemming rules changed, so old
        postings are stale under the new tokenization)."""
        start = time.monotonic()
        articles = self.storage.get_all_articles()

        newly_indexed = 0
        already_indexed = 0
        for article in articles:
            result = self.index_article(article["id"], article["title"], article["body_text"])
            if result["status"] == "indexed":
                newly_indexed += 1
            else:
                already_indexed += 1

        elapsed = time.monotonic() - start
        stats = {
            "articles_indexed": newly_indexed,
            "articles_already_indexed": already_indexed,
            "elapsed_seconds": round(elapsed, 3),
        }
        logger.info("Incremental index build complete: %s", stats)
        return stats
