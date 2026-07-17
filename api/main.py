"""
FastAPI server exposing the search engine over HTTP.

Phase 3: /search, /health.
Phase 4 additions:
  - LRU query cache in front of QueryProcessor.search() (indexing/query_cache.py)
  - /autocomplete backed by a trie built from article titles (indexing/autocomplete.py)
  - /search reports cache_hit and latency_ms; /health reports cache stats
  - staleness handling: the crawler runs as its own process and indexes
    articles as it goes (Phase 4 incremental indexing), so a long-running
    API process's cache and autocomplete trie can go stale mid-run. Both
    are rebuilt/cleared automatically the moment article_count() changes
    from what was last seen -- see _refresh_if_stale().

Run with:
    uvicorn api.main:app --reload --host 0.0.0.0 --port 8000

Or:
    python run_api.py
"""
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

import config
from api.schemas import AutocompleteResponse, ErrorResponse, HealthResponse, SearchResponse
from indexing.autocomplete import build_from_titles
from indexing.index_builder import IndexBuilder
from indexing.query_cache import LRUQueryCache
from indexing.query_processor import QueryProcessor
from logger_config import get_logger
from storage import get_storage

logger = get_logger(__name__)

# One process-wide storage instance, shared across requests -- per the
# README's Phase 3 design note (QueryProcessor/IndexBuilder are both
# constructed from a BaseStorage, so the API layer just needs to hold
# one and reuse it).
_state: dict = {}


def _build_autocomplete(storage):
    titles = [row["title"] for row in storage.get_all_articles()]
    return build_from_titles(titles, max_phrase_words=config.AUTOCOMPLETE_MAX_PHRASE_WORDS)


def _refresh_if_stale():
    """The crawler (a separate process) indexes articles as it crawls
    (Phase 4). If it has added articles since this API process last
    checked, the query cache may hold stale rankings and the
    autocomplete trie is missing new titles -- so rebuild/clear both.
    article_count() is a cheap COUNT(*), fine to check on every request
    at this project's scale."""
    storage = _state["storage"]
    current_count = storage.article_count()
    if current_count != _state.get("last_seen_count"):
        logger.info(
            "Article count changed (%s -> %s): rebuilding autocomplete trie and clearing query cache.",
            _state.get("last_seen_count"), current_count,
        )
        _state["autocomplete"] = _build_autocomplete(storage)
        _state["cache"].clear()
        _state["last_seen_count"] = current_count


@asynccontextmanager
async def lifespan(app: FastAPI):
    storage = get_storage()
    _state["storage"] = storage
    _state["processor"] = QueryProcessor(storage)
    _state["cache"] = LRUQueryCache(maxsize=config.QUERY_CACHE_MAXSIZE)

    if storage.article_count() == 0:
        logger.warning("No articles in the database. Run 'python crawl.py' first.")
    elif not storage.index_is_built():
        logger.info("No search index found on startup -- building it now.")
        stats = IndexBuilder(storage).build()
        logger.info(
            "Indexed %d articles, %d unique terms (%.2fs).",
            stats["articles_indexed"], stats["vocabulary_size"], stats["elapsed_seconds"],
        )
    else:
        logger.info("Search index already present -- skipping build.")

    _state["autocomplete"] = _build_autocomplete(storage)
    _state["last_seen_count"] = storage.article_count()

    yield

    storage.close()


app = FastAPI(
    title="Financial News Search API",
    description="BM25-ranked search over crawled financial news articles.",
    version="0.4.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)


# -- Error handling -----------------------------------------------------------
# FastAPI/Pydantic already return 422 with a useful body for validation
# errors; we just reshape it to the same {"detail": "..."} envelope as
# every other error response so the frontend has one shape to handle.

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = first["loc"][-1] if first.get("loc") else "request"
    message = f"Invalid {field}: {first['msg']}"
    return JSONResponse(status_code=422, content={"detail": message})


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request, exc: StarletteHTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


# -- Routes -------------------------------------------------------------------

@app.get("/health", response_model=HealthResponse)
async def health():
    storage = _state["storage"]
    return HealthResponse(
        status="ok",
        articles_indexed=storage.article_count(),
        index_ready=storage.index_is_built(),
        cache=_state["cache"].stats(),
        autocomplete_vocabulary=_state["autocomplete"].titles_indexed,
    )


@app.get(
    "/search",
    response_model=SearchResponse,
    responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def search(
    q: str = Query(
        ...,
        min_length=config.MIN_QUERY_LENGTH,
        max_length=config.MAX_QUERY_LENGTH,
        description="Search query text.",
    ),
    top_k: int = Query(
        config.DEFAULT_TOP_K,
        ge=1,
        le=config.MAX_TOP_K,
        description="Maximum number of results to return.",
    ),
):
    start = time.perf_counter()
    _refresh_if_stale()
    storage = _state["storage"]

    if storage.article_count() == 0:
        return JSONResponse(
            status_code=503,
            content={"detail": "No articles indexed yet. Run 'python crawl.py' and 'python build_index.py' first."},
        )

    query_text = q.strip()
    if not query_text:
        return JSONResponse(status_code=422, content={"detail": "Invalid q: query cannot be blank."})

    cache: LRUQueryCache = _state["cache"]
    cached_results = cache.get(query_text, top_k)
    if cached_results is not None:
        results = cached_results
        cache_hit = True
    else:
        processor: QueryProcessor = _state["processor"]
        results = processor.search(query_text, top_k=top_k)
        cache.put(query_text, top_k, results)
        cache_hit = False

    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    return SearchResponse(
        query=query_text, total_results=len(results), results=results,
        cache_hit=cache_hit, latency_ms=latency_ms,
    )


@app.get(
    "/autocomplete",
    response_model=AutocompleteResponse,
    responses={422: {"model": ErrorResponse}},
)
async def autocomplete(
    prefix: str = Query(
        ...,
        min_length=config.MIN_PREFIX_LENGTH,
        max_length=config.MAX_PREFIX_LENGTH,
        description="Partial query to complete.",
    ),
    limit: int = Query(
        config.AUTOCOMPLETE_DEFAULT_LIMIT,
        ge=1,
        le=config.AUTOCOMPLETE_MAX_LIMIT,
        description="Maximum number of suggestions to return.",
    ),
):
    _refresh_if_stale()
    trie = _state["autocomplete"]
    suggestions = trie.suggest(prefix, limit=limit)
    return AutocompleteResponse(prefix=prefix, suggestions=suggestions)
