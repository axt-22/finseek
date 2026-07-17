import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from indexing.index_builder import IndexBuilder
from indexing.preprocessor import preprocess
from storage.sqlite_storage import SQLiteStorage


def make_temp_storage():
    tmp_dir = tempfile.mkdtemp()
    return SQLiteStorage(db_path=os.path.join(tmp_dir, "test.db"), schema_path=config.SCHEMA_PATH)


def seed_articles(storage):
    storage.save_article(
        url="https://example.com/a", title="Tesla earnings beat expectations",
        source="reuters.com", publication_date="2026-07-01",
        body_text="Tesla reported record quarterly earnings, beating analyst expectations.",
    )
    storage.save_article(
        url="https://example.com/b", title="Fed signals rate pause",
        source="cnbc.com", publication_date="2026-07-02",
        body_text="The Federal Reserve signaled it would pause interest rate hikes.",
    )
    storage.save_article(
        url="https://example.com/c", title="Oil prices climb on supply fears",
        source="marketwatch.com", publication_date="2026-07-03",
        body_text="Oil prices climbed sharply amid growing supply concerns in the market.",
    )


def test_build_populates_terms_and_postings():
    storage = make_temp_storage()
    seed_articles(storage)

    stats = IndexBuilder(storage).build()

    assert stats["articles_indexed"] == 3
    assert stats["vocabulary_size"] > 0
    assert storage.index_is_built() is True

    # A term that appears in article A's title/body should have a posting
    # pointing back at article A with the correct term frequency.
    term_id = storage.get_term_id("earn")  # stem of "earnings"/"earning"
    assert term_id is not None
    postings = storage.get_postings_for_term(term_id)
    assert len(postings) >= 1
    storage.close()


def test_document_stats_recorded_for_every_article():
    storage = make_temp_storage()
    seed_articles(storage)
    IndexBuilder(storage).build()

    total_docs, avg_len = storage.get_corpus_stats()
    assert total_docs == 3
    assert avg_len > 0
    storage.close()


def test_rebuild_clears_previous_index():
    storage = make_temp_storage()
    seed_articles(storage)
    IndexBuilder(storage).build()
    first_vocab_term_id = storage.get_term_id("tesla")
    assert first_vocab_term_id is not None

    # Add a new article and rebuild -- the old term ids shouldn't linger
    # duplicated, and the new content should be searchable.
    storage.save_article(
        url="https://example.com/d", title="Bitcoin rallies",
        source="cnbc.com", publication_date="2026-07-04",
        body_text="Bitcoin rallied as investors piled into crypto markets.",
    )
    stats = IndexBuilder(storage).build()
    assert stats["articles_indexed"] == 4
    assert storage.get_term_id("bitcoin") is not None
    storage.close()


def test_term_frequency_counts_repeated_words():
    storage = make_temp_storage()
    storage.save_article(
        url="https://example.com/repeat", title="Earnings earnings earnings",
        source="reuters.com", publication_date="2026-07-01",
        body_text="Earnings season. Earnings reports. More earnings ahead.",
    )
    IndexBuilder(storage).build()

    term_id = storage.get_term_id("earn")
    postings = storage.get_postings_for_term(term_id)
    assert len(postings) == 1
    expected_count = len([t for t in preprocess(
        "Earnings earnings earnings\nEarnings season. Earnings reports. More earnings ahead."
    ) if t == "earn"])
    assert postings[0]["term_frequency"] == expected_count
    storage.close()


# -- Phase 4: incremental indexing -------------------------------------------

def test_index_article_matches_full_build():
    """Indexing articles one-at-a-time via index_article() should produce
    the exact same postings/doc-stats a full build() would, for the same
    corpus -- incremental is a different code path to the same result,
    not a different index."""
    storage_incremental = make_temp_storage()
    storage_full = make_temp_storage()
    seed_articles(storage_incremental)
    seed_articles(storage_full)

    builder = IndexBuilder(storage_incremental)
    for article in storage_incremental.get_all_articles():
        builder.index_article(article["id"], article["title"], article["body_text"])

    IndexBuilder(storage_full).build()

    term_id_inc = storage_incremental.get_term_id("earn")
    term_id_full = storage_full.get_term_id("earn")
    assert term_id_inc is not None and term_id_full is not None

    postings_inc = {p["article_id"]: p["term_frequency"] for p in storage_incremental.get_postings_for_term(term_id_inc)}
    postings_full = {p["article_id"]: p["term_frequency"] for p in storage_full.get_postings_for_term(term_id_full)}
    assert postings_inc == postings_full

    docs_inc, avg_inc = storage_incremental.get_corpus_stats()
    docs_full, avg_full = storage_full.get_corpus_stats()
    assert docs_inc == docs_full == 3
    assert avg_inc == avg_full

    storage_incremental.close()
    storage_full.close()


def test_index_article_does_not_touch_other_documents():
    """The whole point of incremental indexing: adding a new article
    must not rewrite postings for articles already in the index."""
    storage = make_temp_storage()
    seed_articles(storage)
    builder = IndexBuilder(storage)
    for article in storage.get_all_articles():
        builder.index_article(article["id"], article["title"], article["body_text"])

    term_id = storage.get_term_id("earn")
    postings_before = {p["article_id"]: p["term_frequency"] for p in storage.get_postings_for_term(term_id)}

    storage.save_article(
        url="https://example.com/d", title="Bitcoin rallies on ETF inflows",
        source="cnbc.com", publication_date="2026-07-04",
        body_text="Bitcoin rallied sharply as ETF inflows accelerated this week.",
    )
    new_id = storage.get_article_id_by_url("https://example.com/d")
    builder.index_article(new_id, "Bitcoin rallies on ETF inflows",
                           "Bitcoin rallied sharply as ETF inflows accelerated this week.")

    postings_after = {p["article_id"]: p["term_frequency"] for p in storage.get_postings_for_term(term_id)}
    assert postings_after == postings_before  # untouched
    assert storage.get_term_id("bitcoin") is not None
    storage.close()


def test_index_article_is_idempotent():
    storage = make_temp_storage()
    storage.save_article(
        url="https://example.com/a", title="Tesla earnings beat expectations",
        source="reuters.com", publication_date="2026-07-01",
        body_text="Tesla reported record quarterly earnings.",
    )
    article_id = storage.get_article_id_by_url("https://example.com/a")
    builder = IndexBuilder(storage)

    first = builder.index_article(article_id, "Tesla earnings beat expectations",
                                   "Tesla reported record quarterly earnings.")
    assert first["status"] == "indexed"

    term_id = storage.get_term_id("earn")
    postings_before = storage.get_postings_for_term(term_id)

    second = builder.index_article(article_id, "Tesla earnings beat expectations",
                                    "Tesla reported record quarterly earnings.")
    assert second["status"] == "already_indexed"
    assert storage.get_postings_for_term(term_id) == postings_before  # no duplicate posting/DF bump
    storage.close()


def test_document_frequency_increments_correctly_across_incremental_adds():
    """Two articles sharing a term should leave that term's
    document_frequency at 2, whether indexed one at a time or together."""
    storage = make_temp_storage()
    builder = IndexBuilder(storage)

    storage.save_article(
        url="https://example.com/a", title="Tesla earnings beat expectations",
        source="reuters.com", publication_date="2026-07-01",
        body_text="Tesla reported record quarterly earnings.",
    )
    id_a = storage.get_article_id_by_url("https://example.com/a")
    builder.index_article(id_a, "Tesla earnings beat expectations", "Tesla reported record quarterly earnings.")

    storage.save_article(
        url="https://example.com/b", title="Earnings season kicks off",
        source="cnbc.com", publication_date="2026-07-02",
        body_text="Wall Street braces for a busy earnings season.",
    )
    id_b = storage.get_article_id_by_url("https://example.com/b")
    builder.index_article(id_b, "Earnings season kicks off", "Wall Street braces for a busy earnings season.")

    term_id = storage.get_term_id("earn")
    row = storage._get_conn().execute("SELECT document_frequency FROM terms WHERE id = ?", (term_id,)).fetchone()
    assert row["document_frequency"] == 2
    storage.close()


def test_build_incremental_only_indexes_missing_articles():
    storage = make_temp_storage()
    seed_articles(storage)  # 3 articles, none indexed yet

    builder = IndexBuilder(storage)
    stats = builder.build_incremental()
    assert stats["articles_indexed"] == 3
    assert stats["articles_already_indexed"] == 0

    # Add a 4th article without indexing it, then catch up.
    storage.save_article(
        url="https://example.com/d", title="Bitcoin rallies",
        source="cnbc.com", publication_date="2026-07-04",
        body_text="Bitcoin rallied as investors piled into crypto markets.",
    )
    stats2 = builder.build_incremental()
    assert stats2["articles_indexed"] == 1        # only the new one
    assert stats2["articles_already_indexed"] == 3  # the first 3, untouched
    storage.close()


def test_index_article_under_concurrent_crawler_threads():
    """Simulates what the crawler actually does: many worker threads each
    calling index_article() for a different article at the same time, on
    a storage instance with thread-local connections. Without the
    IndexBuilder-level lock, this either raises 'database is locked' or
    silently races on shared terms; with it, every article is indexed
    exactly once and shared-term document_frequency is exact."""
    import threading

    storage = make_temp_storage()
    builder = IndexBuilder(storage)
    n = 12
    article_ids = []
    for i in range(n):
        storage.save_article(
            url=f"https://example.com/concurrent-{i}",
            title="Tesla earnings report",
            source="reuters.com", publication_date="2026-07-01",
            body_text=f"Tesla reported earnings for period {i}, beating expectations.",
        )
        article_ids.append(storage.get_article_id_by_url(f"https://example.com/concurrent-{i}"))

    errors = []

    def worker(article_id, i):
        try:
            builder.index_article(article_id, "Tesla earnings report",
                                   f"Tesla reported earnings for period {i}, beating expectations.")
        except Exception as e:  # pragma: no cover - failure path
            errors.append(e)

    threads = [threading.Thread(target=worker, args=(aid, i)) for i, aid in enumerate(article_ids)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == [], f"concurrent indexing raised: {errors}"

    term_id = storage.get_term_id("earn")
    row = storage._get_conn().execute(
        "SELECT document_frequency FROM terms WHERE id = ?", (term_id,)
    ).fetchone()
    assert row["document_frequency"] == n  # every article counted exactly once

    total_docs, _ = storage.get_corpus_stats()
    assert total_docs == n
    storage.close()
