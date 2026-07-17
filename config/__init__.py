"""
config package.

Split into focused modules (crawler / database / logging / search) so the
project doesn't end up with one enormous settings file. Everything is
re-exported here so existing code can keep doing:

    import config
    config.MAX_PAGES
    config.DATABASE_PATH

...without caring which submodule a setting actually lives in. New code
is welcome to import the submodules directly instead:

    from config import crawler as crawler_config
    crawler_config.MAX_PAGES
"""
from .base import BASE_DIR
from .crawler import (
    ALLOWED_DOMAINS,
    SEED_URLS,
    MAX_PAGES,
    NUM_THREADS,
    REQUEST_TIMEOUT,
    RATE_LIMIT_SECONDS,
    MAX_RETRIES,
    MIN_BODY_LENGTH,
    USER_AGENT,
)
from .database import DATA_DIR, DATABASE_PATH, SCHEMA_PATH
from .logging import LOG_DIR, LOG_FILE, LOG_LEVEL
from .search import (
    MIN_TOKEN_LENGTH,
    USE_STEMMING,
    BM25_K1,
    BM25_B,
    DEFAULT_TOP_K,
    SNIPPET_LENGTH,
    INDEX_BUILD_BATCH_SIZE,
)
from .api import (
    API_HOST,
    API_PORT,
    CORS_ORIGINS,
    MIN_QUERY_LENGTH,
    MAX_QUERY_LENGTH,
    MAX_TOP_K,
    QUERY_CACHE_MAXSIZE,
    AUTOCOMPLETE_MAX_PHRASE_WORDS,
    AUTOCOMPLETE_DEFAULT_LIMIT,
    AUTOCOMPLETE_MAX_LIMIT,
    MIN_PREFIX_LENGTH,
    MAX_PREFIX_LENGTH,
)

__all__ = [
    "BASE_DIR",
    "ALLOWED_DOMAINS", "SEED_URLS", "MAX_PAGES", "NUM_THREADS",
    "REQUEST_TIMEOUT", "RATE_LIMIT_SECONDS", "MAX_RETRIES", "MIN_BODY_LENGTH",
    "USER_AGENT",
    "DATA_DIR", "DATABASE_PATH", "SCHEMA_PATH",
    "LOG_DIR", "LOG_FILE", "LOG_LEVEL",
    "MIN_TOKEN_LENGTH", "USE_STEMMING",
    "BM25_K1", "BM25_B",
    "DEFAULT_TOP_K", "SNIPPET_LENGTH",
    "INDEX_BUILD_BATCH_SIZE",
    "API_HOST", "API_PORT", "CORS_ORIGINS",
    "MIN_QUERY_LENGTH", "MAX_QUERY_LENGTH", "MAX_TOP_K",
    "QUERY_CACHE_MAXSIZE", "AUTOCOMPLETE_MAX_PHRASE_WORDS",
    "AUTOCOMPLETE_DEFAULT_LIMIT", "AUTOCOMPLETE_MAX_LIMIT",
    "MIN_PREFIX_LENGTH", "MAX_PREFIX_LENGTH",
]
