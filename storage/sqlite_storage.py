"""
SQLite implementation of BaseStorage.

Uses one connection per thread (sqlite3 connections aren't safe to share
across threads) plus a single global write lock, since the crawler writes
from multiple worker threads concurrently.

Concurrency model
------------------
SQLite allows any number of concurrent readers but only one writer at a
time; a second connection that tries to write while another connection
has an open (uncommitted) write transaction gets SQLITE_BUSY, which
Python surfaces as "sqlite3.OperationalError: database is locked" once
busy_timeout is exceeded.

Holding `_write_lock` only around a single conn.execute() call is not
enough to prevent that: a caller that issues several writes before
committing (e.g. indexing one article touches terms, posting_lists, and
document_stats) would release the lock between each individual
statement even though its SQLite-level transaction is still open on its
connection - so another thread's completely unrelated single-statement
write (e.g. mark_visited) can acquire the lock, run, and collide with
that still-open transaction and get locked out.

`transaction()` is the fix: every write - single- or multi-statement -
holds `_write_lock` continuously from its first write to its commit (or
rollback). The lock is a threading.RLock so a method that itself uses
`transaction()` internally (like get_or_create_term_id) can still be
called from inside a caller's own `with self.transaction():` block
without deadlocking.
"""
import contextlib
import os
import sqlite3
import threading
from datetime import datetime, timezone

import config
from logger_config import get_logger
from storage.base_storage import BaseStorage

logger = get_logger(__name__)


class SQLiteStorage(BaseStorage):
    def __init__(self, db_path: str = config.DATABASE_PATH, schema_path: str = config.SCHEMA_PATH):
        self.db_path = db_path
        self.schema_path = schema_path
        self._local = threading.local()
        # Reentrant: transaction() and the individual write methods (which
        # may call each other, e.g. index_article() calling
        # get_or_create_term_id()) all take this same lock, so it must be
        # safe to acquire more than once from the thread already holding it.
        self._write_lock = threading.RLock()
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._init_schema()

    # -- connection management ------------------------------------------------
    def _get_conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.db_path, timeout=30)
            conn.row_factory = sqlite3.Row
            # WAL: readers never block writers and vice versa (only two
            # concurrent writers still serialize, which _write_lock already
            # guarantees at the Python level).
            conn.execute("PRAGMA journal_mode=WAL;")
            # Belt-and-suspenders alongside connect(timeout=30): have SQLite
            # itself retry for 30s against a busy database before giving up,
            # in case this connection's busy handler wasn't set from the
            # `timeout` kwarg for some reason.
            conn.execute("PRAGMA busy_timeout=30000;")
            # NORMAL is the standard safe pairing with WAL: still durable
            # across an application crash, just skips an fsync that FULL
            # mode does on every commit but WAL's checkpointing makes
            # unnecessary. Meaningfully faster under the crawler's many
            # small commits without weakening the guarantees we rely on.
            conn.execute("PRAGMA synchronous=NORMAL;")
            self._local.conn = conn
        return conn

    @contextlib.contextmanager
    def transaction(self):
        """Hold the write lock for one logical write - however many
        statements it takes - then commit, or roll back if it raised.

        Use this (instead of touching _write_lock directly) for every
        write, including multi-statement ones: the lock must stay held
        until the transaction is actually committed, not just until the
        last statement was issued, or another thread can slip in a write
        on its own connection while this one is still open and get
        "database is locked" against a lock that - from the Python
        side - looks free.
        """
        conn = self._get_conn()
        with self._write_lock:
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def _init_schema(self):
        with open(self.schema_path, "r") as f:
            schema_sql = f.read()
        with self.transaction() as conn:
            conn.executescript(schema_sql)
        logger.info("Storage schema ready at %s", self.db_path)

    def close(self):
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None

    # -- articles ---------------------------------------------------------------
    def save_article(self, url: str, title: str, source: str,
                      publication_date: str, body_text: str) -> bool:
        crawled_at = datetime.now(timezone.utc).isoformat()
        try:
            with self.transaction() as conn:
                conn.execute(
                    """INSERT INTO articles (url, title, source, publication_date, body_text, crawled_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (url, title, source, publication_date, body_text, crawled_at),
                )
            return True
        except sqlite3.IntegrityError:
            # URL already present -> duplicate, ignore.
            return False

    def get_article_id_by_url(self, url: str):
        conn = self._get_conn()
        row = conn.execute("SELECT id FROM articles WHERE url = ?", (url,)).fetchone()
        return row["id"] if row else None

    def article_count(self) -> int:
        conn = self._get_conn()
        row = conn.execute("SELECT COUNT(*) AS c FROM articles").fetchone()
        return row["c"]

    def get_all_articles(self):
        conn = self._get_conn()
        return conn.execute("SELECT * FROM articles ORDER BY id").fetchall()

    # -- visited urls -------------------------------------------------------------
    def is_visited(self, url: str) -> bool:
        conn = self._get_conn()
        row = conn.execute("SELECT 1 FROM visited_urls WHERE url = ?", (url,)).fetchone()
        return row is not None

    def mark_visited(self, url: str, status: str = "stored"):
        visited_at = datetime.now(timezone.utc).isoformat()
        with self.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO visited_urls (url, visited_at, status) VALUES (?, ?, ?)",
                (url, visited_at, status),
            )

    def visited_count(self) -> int:
        conn = self._get_conn()
        row = conn.execute("SELECT COUNT(*) AS c FROM visited_urls").fetchone()
        return row["c"]

    # -- search index (Phase 2) --------------------------------------------------
    def clear_search_index(self):
        with self.transaction() as conn:
            conn.execute("DELETE FROM posting_lists")
            conn.execute("DELETE FROM document_stats")
            conn.execute("DELETE FROM terms")
        logger.info("Search index cleared")

    def insert_term(self, term: str, document_frequency: int) -> int:
        conn = self._get_conn()
        with self._write_lock:
            cursor = conn.execute(
                "INSERT INTO terms (term, document_frequency) VALUES (?, ?)",
                (term, document_frequency),
            )
            return cursor.lastrowid

    def increment_document_frequency(self, term_id: int, by: int = 1):
        conn = self._get_conn()
        with self._write_lock:
            conn.execute(
                "UPDATE terms SET document_frequency = document_frequency + ? WHERE id = ?",
                (by, term_id),
            )

    def get_or_create_term_id(self, term: str) -> int:
        with self._write_lock:
            conn = self._get_conn()
            row = conn.execute("SELECT id FROM terms WHERE term = ?", (term,)).fetchone()
            if row:
                return row["id"]
            with self.transaction() as conn:
                cursor = conn.execute(
                    "INSERT INTO terms (term, document_frequency) VALUES (?, 0)", (term,)
                )
                # Commit immediately (unlike insert_term/insert_posting, which
                # the full build() batches on purpose for speed) so a caller
                # using this standalone - not inside another transaction() -
                # never leaves an open write transaction on this connection
                # after returning. When it IS called from inside an outer
                # transaction() (e.g. index_article()), this early commit is
                # harmless: _write_lock is reentrant, so the outer caller
                # still holds it and nothing else can interleave.
                return cursor.lastrowid

    def insert_posting(self, term_id: int, article_id: int, term_frequency: int):
        conn = self._get_conn()
        with self._write_lock:
            conn.execute(
                """INSERT OR REPLACE INTO posting_lists (term_id, article_id, term_frequency)
                   VALUES (?, ?, ?)""",
                (term_id, article_id, term_frequency),
            )

    def insert_document_stats(self, article_id: int, doc_length: int, unique_term_count: int):
        conn = self._get_conn()
        indexed_at = datetime.now(timezone.utc).isoformat()
        with self._write_lock:
            conn.execute(
                """INSERT OR REPLACE INTO document_stats
                   (article_id, doc_length, unique_term_count, indexed_at)
                   VALUES (?, ?, ?, ?)""",
                (article_id, doc_length, unique_term_count, indexed_at),
            )

    def commit(self):
        """Flush pending writes made under a still-open transaction() block
        on this thread's connection. Kept for any caller batching several
        of the write methods above by hand; index_builder now prefers
        wrapping such batches in `with storage.transaction():` instead,
        which commits (or rolls back) automatically."""
        with self._write_lock:
            self._get_conn().commit()

    def index_is_built(self) -> bool:
        conn = self._get_conn()
        row = conn.execute("SELECT COUNT(*) AS c FROM terms").fetchone()
        return row["c"] > 0

    def get_term_id(self, term: str):
        conn = self._get_conn()
        row = conn.execute("SELECT id FROM terms WHERE term = ?", (term,)).fetchone()
        return row["id"] if row else None

    def get_postings_for_term(self, term_id: int):
        conn = self._get_conn()
        return conn.execute(
            "SELECT article_id, term_frequency FROM posting_lists WHERE term_id = ?",
            (term_id,),
        ).fetchall()

    def get_document_length(self, article_id: int):
        conn = self._get_conn()
        row = conn.execute(
            "SELECT doc_length FROM document_stats WHERE article_id = ?", (article_id,)
        ).fetchone()
        return row["doc_length"] if row else None

    def get_corpus_stats(self):
        conn = self._get_conn()
        row = conn.execute(
            "SELECT COUNT(*) AS n, AVG(doc_length) AS avg_len FROM document_stats"
        ).fetchone()
        total_docs = row["n"] or 0
        avg_doc_length = row["avg_len"] or 0.0
        return total_docs, avg_doc_length

    def get_articles_by_ids(self, article_ids):
        if not article_ids:
            return []
        conn = self._get_conn()
        placeholders = ",".join("?" for _ in article_ids)
        return conn.execute(
            f"SELECT * FROM articles WHERE id IN ({placeholders})", list(article_ids)
        ).fetchall()
