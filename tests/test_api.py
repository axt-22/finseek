import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from fastapi.testclient import TestClient

import config
from indexing.index_builder import IndexBuilder
from storage.sqlite_storage import SQLiteStorage


def make_test_db(with_articles: bool = True) -> str:
    tmp_dir = tempfile.mkdtemp()
    db_path = os.path.join(tmp_dir, "test.db")
    storage = SQLiteStorage(db_path=db_path, schema_path=config.SCHEMA_PATH)
    if with_articles:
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
        IndexBuilder(storage).build()
    storage.close()
    return db_path


@pytest.fixture
def client(monkeypatch):
    """Fresh TestClient per test, pointed at an isolated temp DB so tests
    never touch data/news.db. Import happens inside the fixture (after
    the monkeypatch) so api.main reads the patched config.DATABASE_PATH
    when its lifespan builds storage."""
    db_path = make_test_db(with_articles=True)
    monkeypatch.setattr(config, "DATABASE_PATH", db_path)

    sys.modules.pop("api.main", None)
    from api.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture
def empty_client(monkeypatch):
    db_path = make_test_db(with_articles=False)
    monkeypatch.setattr(config, "DATABASE_PATH", db_path)

    sys.modules.pop("api.main", None)
    from api.main import app
    with TestClient(app) as c:
        yield c


# -- /health -------------------------------------------------------------

def test_health_reports_ready_when_indexed(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["articles_indexed"] == 2
    assert body["index_ready"] is True


def test_health_reports_zero_articles_when_empty(empty_client):
    resp = empty_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["articles_indexed"] == 0


# -- /search: happy path ---------------------------------------------------

def test_search_returns_ranked_results(client):
    resp = client.get("/search", params={"q": "Tesla earnings"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["query"] == "Tesla earnings"
    assert body["total_results"] >= 1
    assert body["results"][0]["source"] == "reuters.com"


def test_search_result_shape_matches_query_processor(client):
    resp = client.get("/search", params={"q": "Federal Reserve rate"})
    assert resp.status_code == 200
    result = resp.json()["results"][0]
    for field in ("article_id", "score", "title", "source", "publication_date", "url", "snippet"):
        assert field in result


def test_search_respects_top_k(client):
    resp = client.get("/search", params={"q": "the rate earnings", "top_k": 1})
    assert resp.status_code == 200
    assert len(resp.json()["results"]) <= 1


def test_search_unmatched_query_returns_empty_list(client):
    resp = client.get("/search", params={"q": "xyzzy nonexistent gibberish"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["results"] == []
    assert body["total_results"] == 0


# -- /search: validation ----------------------------------------------------

def test_search_missing_query_param_is_422(client):
    resp = client.get("/search")
    assert resp.status_code == 422
    assert "detail" in resp.json()


def test_search_blank_query_is_422(client):
    resp = client.get("/search", params={"q": "   "})
    assert resp.status_code == 422


def test_search_query_too_long_is_422(client):
    resp = client.get("/search", params={"q": "a" * 500})
    assert resp.status_code == 422


def test_search_top_k_out_of_range_is_422(client):
    resp = client.get("/search", params={"q": "tesla", "top_k": 0})
    assert resp.status_code == 422

    resp = client.get("/search", params={"q": "tesla", "top_k": 9999})
    assert resp.status_code == 422


# -- /search: no articles indexed -------------------------------------------

def test_search_with_no_articles_returns_503(empty_client):
    resp = empty_client.get("/search", params={"q": "tesla"})
    assert resp.status_code == 503
    assert "detail" in resp.json()


# -- Phase 4: latency + cache -------------------------------------------------

def test_search_response_includes_latency_and_cache_hit_fields(client):
    resp = client.get("/search", params={"q": "Tesla earnings"})
    body = resp.json()
    assert "latency_ms" in body and isinstance(body["latency_ms"], (int, float))
    assert body["cache_hit"] is False  # first request for this query


def test_repeat_query_is_served_from_cache(client):
    first = client.get("/search", params={"q": "Tesla earnings"}).json()
    second = client.get("/search", params={"q": "Tesla earnings"}).json()

    assert first["cache_hit"] is False
    assert second["cache_hit"] is True
    assert second["results"] == first["results"]


def test_health_reports_cache_stats(client):
    client.get("/search", params={"q": "Tesla earnings"})   # miss
    client.get("/search", params={"q": "Tesla earnings"})   # hit

    body = client.get("/health").json()
    assert body["cache"]["hits"] >= 1
    assert body["cache"]["misses"] >= 1
    assert body["cache"]["maxsize"] == config.QUERY_CACHE_MAXSIZE


# -- Phase 4: autocomplete -----------------------------------------------------

def test_autocomplete_returns_matching_phrase(client):
    resp = client.get("/autocomplete", params={"prefix": "Tes"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["prefix"] == "Tes"
    assert "Tesla" in body["suggestions"]


def test_autocomplete_no_match_returns_empty_list(client):
    resp = client.get("/autocomplete", params={"prefix": "zzzznomatch"})
    assert resp.status_code == 200
    assert resp.json()["suggestions"] == []


def test_autocomplete_respects_limit(client):
    resp = client.get("/autocomplete", params={"prefix": "e", "limit": 1})
    assert resp.status_code == 200
    assert len(resp.json()["suggestions"]) <= 1


def test_autocomplete_missing_prefix_is_422(client):
    resp = client.get("/autocomplete")
    assert resp.status_code == 422


def test_autocomplete_works_with_no_articles(empty_client):
    resp = empty_client.get("/autocomplete", params={"prefix": "tesla"})
    assert resp.status_code == 200
    assert resp.json()["suggestions"] == []


def test_health_reports_autocomplete_vocabulary_size(client):
    body = client.get("/health").json()
    assert body["autocomplete_vocabulary"] == 2  # 2 articles seeded by make_test_db


# -- Phase 4: staleness refresh -------------------------------------------------

def test_new_article_is_searchable_and_autocompletable_without_restart(client):
    """Simulates the crawler (a separate process) adding an article while
    this API instance keeps running: _refresh_if_stale() should pick it
    up on the next request, both for search and for autocomplete."""
    from api.main import _state

    _state["storage"].save_article(
        url="https://example.com/c", title="Nvidia unveils new chip",
        source="cnbc.com", publication_date="2026-07-05",
        body_text="Nvidia unveiled a new AI chip on Wednesday, sending shares higher.",
    )
    from indexing.index_builder import IndexBuilder
    article_id = _state["storage"].get_article_id_by_url("https://example.com/c")
    IndexBuilder(_state["storage"]).index_article(article_id, "Nvidia unveils new chip",
                                                   "Nvidia unveiled a new AI chip on Wednesday, sending shares higher.")

    search_resp = client.get("/search", params={"q": "Nvidia chip"}).json()
    assert search_resp["total_results"] == 1

    autocomplete_resp = client.get("/autocomplete", params={"prefix": "Nvi"}).json()
    assert "Nvidia" in autocomplete_resp["suggestions"]

    health = client.get("/health").json()
    assert health["articles_indexed"] == 3
    assert health["autocomplete_vocabulary"] == 3
