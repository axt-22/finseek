import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from indexing.index_builder import IndexBuilder
from indexing.query_processor import QueryProcessor
from storage.sqlite_storage import SQLiteStorage


def make_indexed_storage():
    tmp_dir = tempfile.mkdtemp()
    storage = SQLiteStorage(db_path=os.path.join(tmp_dir, "test.db"), schema_path=config.SCHEMA_PATH)
    storage.save_article(
        url="https://example.com/a", title="Tesla earnings beat expectations",
        source="reuters.com", publication_date="2026-07-01",
        body_text=("Tesla reported record quarterly earnings on Tuesday, "
                    "beating Wall Street's expectations for the third straight quarter."),
    )
    storage.save_article(
        url="https://example.com/b", title="Fed signals rate pause",
        source="cnbc.com", publication_date="2026-07-02",
        body_text="The Federal Reserve signaled it would pause interest rate hikes this year.",
    )
    storage.save_article(
        url="https://example.com/c", title="Oil prices climb on supply fears",
        source="marketwatch.com", publication_date="2026-07-03",
        body_text="Oil prices climbed sharply amid growing concerns over global crude supply.",
    )
    IndexBuilder(storage).build()
    return storage


def test_search_returns_relevant_article_first():
    storage = make_indexed_storage()
    processor = QueryProcessor(storage)

    results = processor.search("Tesla earnings")

    assert len(results) >= 1
    assert results[0]["source"] == "reuters.com"
    assert results[0]["score"] > 0
    storage.close()


def test_search_results_are_sorted_descending_by_score():
    storage = make_indexed_storage()
    processor = QueryProcessor(storage)

    results = processor.search("oil supply rate")
    scores = [r["score"] for r in results]
    assert scores == sorted(scores, reverse=True)
    storage.close()


def test_search_unmatched_query_returns_empty():
    storage = make_indexed_storage()
    processor = QueryProcessor(storage)

    results = processor.search("xyzzy nonexistent gibberish")
    assert results == []
    storage.close()


def test_search_empty_query_returns_empty():
    storage = make_indexed_storage()
    processor = QueryProcessor(storage)

    assert processor.search("") == []
    assert processor.search("the a an") == []  # pure stopwords
    storage.close()


def test_search_respects_top_k():
    storage = make_indexed_storage()
    processor = QueryProcessor(storage)

    results = processor.search("market", top_k=1)
    assert len(results) <= 1
    storage.close()


def test_search_result_includes_expected_fields():
    storage = make_indexed_storage()
    processor = QueryProcessor(storage)

    results = processor.search("Federal Reserve rate")
    assert results
    r = results[0]
    for field in ("article_id", "score", "title", "source", "publication_date", "url", "snippet"):
        assert field in r
    storage.close()
