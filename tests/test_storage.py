import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from storage.sqlite_storage import SQLiteStorage


def make_temp_storage():
    tmp_dir = tempfile.mkdtemp()
    return SQLiteStorage(db_path=os.path.join(tmp_dir, "test.db"), schema_path=config.SCHEMA_PATH)


def test_insert_and_count():
    storage = make_temp_storage()
    inserted = storage.save_article(
        url="https://www.reuters.com/a",
        title="Title A",
        source="reuters.com",
        publication_date="2026-07-09",
        body_text="Some body text about markets and earnings.",
    )
    assert inserted is True
    assert storage.article_count() == 1
    storage.close()


def test_duplicate_url_is_ignored():
    storage = make_temp_storage()
    storage.save_article(
        url="https://www.reuters.com/a", title="T1", source="reuters.com",
        publication_date="2026-07-09", body_text="Body one.",
    )
    inserted_again = storage.save_article(
        url="https://www.reuters.com/a", title="T2 (duplicate attempt)", source="reuters.com",
        publication_date="2026-07-10", body_text="Body two.",
    )
    assert inserted_again is False
    assert storage.article_count() == 1
    storage.close()


def test_visited_urls_tracking():
    storage = make_temp_storage()
    assert storage.is_visited("https://www.reuters.com/a") is False
    storage.mark_visited("https://www.reuters.com/a", status="stored")
    assert storage.is_visited("https://www.reuters.com/a") is True
    assert storage.visited_count() == 1
    storage.close()


def test_reserved_search_tables_exist_but_are_empty():
    """Future-proofing check: Phase 2/5 tables must already exist (no
    migration needed later) but Phase 1 must not have written to them."""
    storage = make_temp_storage()
    conn = storage._get_conn()
    for table in ("terms", "posting_lists", "document_stats", "crawler_metadata"):
        row = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()
        assert row["c"] == 0, f"{table} should exist and be empty in Phase 1"
    storage.close()


# -- Phase 4: incremental indexing support -----------------------------------

def test_get_article_id_by_url():
    storage = make_temp_storage()
    storage.save_article(
        url="https://www.reuters.com/a", title="Title A", source="reuters.com",
        publication_date="2026-07-09", body_text="Body text here about markets.",
    )
    article_id = storage.get_article_id_by_url("https://www.reuters.com/a")
    assert isinstance(article_id, int)
    assert storage.get_article_id_by_url("https://www.reuters.com/nonexistent") is None
    storage.close()


def test_get_or_create_term_id_is_stable_and_starts_at_zero_df():
    storage = make_temp_storage()
    id1 = storage.get_or_create_term_id("tesla")
    id2 = storage.get_or_create_term_id("tesla")  # same term -> same id, no duplicate row
    assert id1 == id2

    row = storage._get_conn().execute(
        "SELECT COUNT(*) AS c FROM terms WHERE term = ?", ("tesla",)
    ).fetchone()
    assert row["c"] == 1

    df_row = storage._get_conn().execute(
        "SELECT document_frequency FROM terms WHERE id = ?", (id1,)
    ).fetchone()
    assert df_row["document_frequency"] == 0  # caller increments separately
    storage.close()


def test_increment_document_frequency():
    storage = make_temp_storage()
    term_id = storage.get_or_create_term_id("tesla")
    storage.increment_document_frequency(term_id)
    storage.increment_document_frequency(term_id, by=2)

    row = storage._get_conn().execute(
        "SELECT document_frequency FROM terms WHERE id = ?", (term_id,)
    ).fetchone()
    assert row["document_frequency"] == 3
    storage.close()


def test_get_or_create_term_id_concurrent_new_terms_does_not_raise():
    """Regression guard for the race this method exists to close: many
    threads racing to create the SAME brand-new term must not raise an
    IntegrityError, and must converge on exactly one row/id."""
    import threading

    storage = make_temp_storage()
    results = []
    errors = []

    def worker():
        try:
            results.append(storage.get_or_create_term_id("racey-term"))
        except Exception as e:  # pragma: no cover - failure path
            errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    assert len(set(results)) == 1  # every thread got the same term id
    row = storage._get_conn().execute(
        "SELECT COUNT(*) AS c FROM terms WHERE term = ?", ("racey-term",)
    ).fetchone()
    assert row["c"] == 1
    storage.close()
