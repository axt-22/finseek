-- Schema for the Financial News Search Engine.
--
-- Phase 1 tables (in active use):
--   articles       - parsed article content
--   visited_urls   - crawl dedup / re-crawl prevention
--
-- Reserved tables (created now, NOT populated until later phases, so no
-- migrations are needed when the index builder and search API arrive):
--   terms              - Phase 2: vocabulary of the inverted index
--   posting_lists       - Phase 2: term -> article mapping for BM25
--   document_stats        - Phase 2: per-article stats BM25 ranking needs
--   crawler_metadata         - Phase 5: per-domain crawl observability

-- =========================== Phase 1 (active) ===========================

CREATE TABLE IF NOT EXISTS articles (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    url               TEXT UNIQUE NOT NULL,
    title             TEXT,
    source            TEXT,
    publication_date  TEXT,
    body_text         TEXT NOT NULL,
    crawled_at        TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_articles_source ON articles(source);
CREATE INDEX IF NOT EXISTS idx_articles_pub_date ON articles(publication_date);

-- Tracks every URL the crawler has already processed (fetched + attempted
-- to parse), independent of whether it produced a stored article. Powers
-- the "visited URL set" requirement and prevents re-crawling.
CREATE TABLE IF NOT EXISTS visited_urls (
    url         TEXT PRIMARY KEY,
    visited_at  TEXT NOT NULL,
    status      TEXT NOT NULL  -- 'stored', 'skipped', 'error'
);

-- ================= Reserved for Phase 2 (Search Engine Core) =================
-- Created now so article storage never needs an ALTER/migration later.
-- Not read from or written to by any Phase 1 code.

-- Vocabulary of the inverted index: one row per unique term across the
-- whole corpus.
CREATE TABLE IF NOT EXISTS terms (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    term                TEXT UNIQUE NOT NULL,
    document_frequency  INTEGER NOT NULL DEFAULT 0  -- # articles containing this term
);

-- The inverted index itself: which articles each term appears in, and how
-- often, which the BM25 ranker needs directly.
CREATE TABLE IF NOT EXISTS posting_lists (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    term_id         INTEGER NOT NULL REFERENCES terms(id),
    article_id      INTEGER NOT NULL REFERENCES articles(id),
    term_frequency  INTEGER NOT NULL,
    positions       TEXT,  -- reserved: JSON list of token offsets (phrase queries)
    UNIQUE(term_id, article_id)
);

CREATE INDEX IF NOT EXISTS idx_posting_lists_term ON posting_lists(term_id);
CREATE INDEX IF NOT EXISTS idx_posting_lists_article ON posting_lists(article_id);

-- Per-document statistics BM25 needs (document length, average document
-- length across the corpus is computed from this table at query time).
CREATE TABLE IF NOT EXISTS document_stats (
    article_id         INTEGER PRIMARY KEY REFERENCES articles(id),
    doc_length         INTEGER NOT NULL,  -- token count after preprocessing
    unique_term_count  INTEGER,
    indexed_at         TEXT
);

-- ================= Reserved for Phase 5 (Production Readiness) =================

-- Per-domain crawl observability: last crawl time, page counts, robots.txt
-- cache freshness. Not required for Phase 1's single-run CLI, but avoids a
-- schema change when scheduled/incremental crawling and monitoring land.
CREATE TABLE IF NOT EXISTS crawler_metadata (
    domain                 TEXT PRIMARY KEY,
    last_crawled_at        TEXT,
    total_pages_crawled    INTEGER NOT NULL DEFAULT 0,
    robots_txt_cached_at   TEXT,
    notes                  TEXT
);
