"""
Storage interface.

The crawler (and later the index builder / search API) should depend on
this interface, not on SQLite directly. Swapping the backend later
(Postgres, a managed search store, whatever) means writing one new class
here and nothing else changes.
"""
from abc import ABC, abstractmethod


class BaseStorage(ABC):
    """Persistence interface for crawled articles and crawl state."""

    @abstractmethod
    def save_article(self, url: str, title: str, source: str,
                      publication_date: str, body_text: str) -> bool:
        """Persist an article. Returns True if newly inserted, False if
        the URL already existed (duplicate)."""
        raise NotImplementedError

    @abstractmethod
    def get_article_id_by_url(self, url: str):
        """Return the article's id, or None if no article with that URL
        exists. Lets a caller that just called save_article() (which only
        returns bool) get the id it needs for incremental indexing
        without a second round of parsing."""
        raise NotImplementedError

    @abstractmethod
    def article_count(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def get_all_articles(self):
        """Return all stored articles. Used for verification now; will be
        what the Phase 2 index builder iterates over."""
        raise NotImplementedError

    @abstractmethod
    def is_visited(self, url: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def mark_visited(self, url: str, status: str):
        raise NotImplementedError

    @abstractmethod
    def visited_count(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def close(self):
        raise NotImplementedError

    # -- search index (Phase 2) --------------------------------------------------
    # The index builder writes through these; the query processor reads
    # through them. Both depend on BaseStorage, not on SQLite directly,
    # for the same reason the crawler does.

    @abstractmethod
    def clear_search_index(self):
        """Wipe terms/posting_lists/document_stats so a full rebuild
        starts from empty (Phase 2 always does a full rebuild;
        incremental indexing is Phase 4)."""
        raise NotImplementedError

    @abstractmethod
    def insert_term(self, term: str, document_frequency: int) -> int:
        """Insert a vocabulary entry, already knowing its corpus-wide
        document frequency (the index builder computes this in memory
        before flushing). Returns the new term id."""
        raise NotImplementedError

    @abstractmethod
    def increment_document_frequency(self, term_id: int, by: int = 1):
        """Bump an existing term's document_frequency -- used when
        incrementally indexing one new article that contains a term
        already in the vocabulary, instead of recomputing it from
        scratch (Phase 4)."""
        raise NotImplementedError

    @abstractmethod
    def get_or_create_term_id(self, term: str) -> int:
        """Atomic find-or-insert for one term (document_frequency starts
        at 0; callers increment it separately). Unlike a plain
        get_term_id() + insert_term() pair, this can't race: the
        crawler indexes multiple articles concurrently across worker
        threads, and two threads seeing the same brand-new term at the
        same time must not both try to INSERT it."""
        raise NotImplementedError

    @abstractmethod
    def insert_posting(self, term_id: int, article_id: int, term_frequency: int):
        raise NotImplementedError

    @abstractmethod
    def insert_document_stats(self, article_id: int, doc_length: int, unique_term_count: int):
        raise NotImplementedError

    @abstractmethod
    def index_is_built(self) -> bool:
        """True if a search index currently exists (terms table non-empty)."""
        raise NotImplementedError

    @abstractmethod
    def get_term_id(self, term: str):
        """Return the term's id, or None if it isn't in the vocabulary."""
        raise NotImplementedError

    @abstractmethod
    def get_postings_for_term(self, term_id: int):
        """Return every (article_id, term_frequency) posting for a term."""
        raise NotImplementedError

    @abstractmethod
    def get_document_length(self, article_id: int):
        raise NotImplementedError

    @abstractmethod
    def get_corpus_stats(self):
        """Return (total_documents, average_document_length) over the
        indexed corpus -- what BM25's length-normalization term needs."""
        raise NotImplementedError

    @abstractmethod
    def get_articles_by_ids(self, article_ids):
        """Return full article rows (title/source/date/url/body) for a
        list of ids, in no particular order -- the query processor
        re-sorts by score itself."""
        raise NotImplementedError
