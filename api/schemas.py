"""
Request/response models for the /search endpoint.

Mirrors the dict shape QueryProcessor.search() already returns
(article_id, score, title, source, publication_date, url, snippet) --
see README's "Design notes for Phase 3". Pydantic just adds validation
and an OpenAPI schema on top of that existing contract.
"""
from typing import Optional

from pydantic import BaseModel, Field

import config


class SearchResult(BaseModel):
    article_id: int
    score: float
    title: Optional[str] = None
    source: Optional[str] = None
    publication_date: Optional[str] = None
    url: str
    snippet: str = ""


class SearchResponse(BaseModel):
    query: str
    total_results: int
    results: list[SearchResult]
    cache_hit: bool = False
    latency_ms: float = 0.0


class ErrorResponse(BaseModel):
    detail: str


class CacheStats(BaseModel):
    size: int
    maxsize: int
    hits: int
    misses: int
    hit_rate: float


class HealthResponse(BaseModel):
    status: str
    articles_indexed: int
    index_ready: bool
    cache: CacheStats
    autocomplete_vocabulary: int


class AutocompleteResponse(BaseModel):
    prefix: str
    suggestions: list[str]


# Query params are validated directly on the route via Query(...), but
# these bounds live in config/api.py so backend and any future docs
# stay in sync with a single source of truth.
QUERY_MIN_LENGTH = config.MIN_QUERY_LENGTH
QUERY_MAX_LENGTH = config.MAX_QUERY_LENGTH
TOP_K_MAX = config.MAX_TOP_K
