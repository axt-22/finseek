# Financial News Search Engine — Phase 1: Foundation & Data Ingestion

## Structure

```
financial_search_engine/
├── config/                      # split by concern, not one giant file
│   ├── base.py                    # shared BASE_DIR
│   ├── crawler.py                   # domains, seeds, threads, rate limit
│   ├── database.py                    # storage paths
│   ├── logging.py                       # log paths/level
│   └── search.py                          # reserved, empty until Phase 2
├── logger_config.py               # shared logging setup (console + rotating file)
├── crawl.py                         # CLI entry point -> python crawl.py
├── crawler/
│   ├── frontier.py                    # thread-safe BFS URL queue + dedup + domain restriction
│   ├── robots.py                        # robots.txt compliance (cached per domain)
│   ├── fetcher.py                         # rate-limited HTTP fetching w/ retries
│   ├── parsers/                             # BaseParser interface + site-specific plug-ins
│   │   ├── base_parser.py                     # abstract interface + shared link extraction
│   │   ├── default_parser.py                    # generic heuristic fallback
│   │   ├── reuters_parser.py, cnbc_parser.py,     # one file per source
│   │   │   yahoo_parser.py, marketwatch_parser.py,
│   │   │   bloomberg_parser.py
│   │   └── registry.py                              # domain -> parser class lookup
│   └── crawler.py                                     # CrawlerManager: Crawler -> Fetcher -> Parser -> Storage
├── storage/
│   ├── schema.sql              # active tables + reserved tables for later phases
│   ├── base_storage.py           # storage interface (BaseStorage)
│   └── sqlite_storage.py           # SQLite implementation of that interface
├── tests/                             # 23 unit tests, all passing
├── data/news.db (generated)             # SQLite DB — created on first run
└── logs/crawler.log (generated)           # rotating log file
```

## What changed since the first draft

**Config is now a package, not one file.** `config/crawler.py`,
`config/database.py`, `config/logging.py` each hold their own settings;
`config/search.py` is an intentionally empty placeholder Phase 2 will fill
in with BM25/tokenizer settings. `import config; config.MAX_PAGES` still
works exactly as before — everything is re-exported from
`config/__init__.py` — so nothing calling into config had to change.

**Parsers are now an interface, not one function.** `BaseParser` defines
four extraction hooks (`extract_title`, `extract_publication_date`,
`extract_body`, `extract_source`) plus a shared `extract_links`.
`DefaultParser` implements the generic heuristic (og:title, `<article>`
tag, etc.) that Phase 1 originally had inline. Each site gets its own
subclass — e.g. `ReutersParser` overrides just `extract_body` to prefer
Reuters' `div[data-testid="ArticleBody"]` container, falling back to the
generic heuristic if that container isn't found. `registry.py` maps
domain -> parser class. **Adding a new source is: write a subclass, add
one line to `PARSER_REGISTRY`** — no crawler or storage changes needed.

**Storage is its own module, behind an interface.** `BaseStorage` defines
the persistence contract (`save_article`, `is_visited`, `get_all_articles`,
etc.); `SQLiteStorage` is the only implementation today. The crawler talks
to `BaseStorage`, not to SQLite directly, so swapping backends later means
writing one new class, not touching the crawler. The pipeline is now
explicitly **Crawler → Fetcher → Parser → Storage** — the Phase 2 index
builder will read from `storage.get_storage()` the same way the crawler
writes to it.

**The database is future-proofed.** `storage/schema.sql` already creates
`terms`, `posting_lists`, `document_stats` (Phase 2: inverted index + BM25
stats) and `crawler_metadata` (Phase 5: crawl observability) — empty,
unused by any Phase 1 code, but present so later phases need zero
migrations. A test (`test_reserved_search_tables_exist_but_are_empty`)
locks in both halves of that: the tables exist, and Phase 1 never writes
to them.

## Setup

```bash
pip install -r requirements.txt
```

## Running it

```bash
python crawl.py
```

Crawls the domains in `config/crawler.py` (`ALLOWED_DOMAINS` /
`SEED_URLS` — Reuters, CNBC, MarketWatch, Yahoo Finance, Bloomberg) and
populates `data/news.db`.

Override anything from the CLI:

```bash
python crawl.py --max-pages 50 --threads 8 --rate-limit 1.5
```

### A note on this sandbox

This container's network can't reach reuters.com/cnbc.com directly, so I
verified the full pipeline against a local fixture "news site"
(`fixture_site/` — an index page + linked articles, one deliberately
too-short stub, plus a `robots.txt`), running the real `crawl.py` command
against it:

```bash
python crawl.py --seed-urls http://127.0.0.1:8899/index.html \
                 --allowed-domains 127.0.0.1 --max-pages 20 --threads 4
```

Result: 3 articles cleanly parsed and stored, the short stub and the
link-only index page both correctly skipped by the boilerplate filter,
robots.txt respected, rate limiting held across 4 threads. **On your own
machine**, with normal internet access, `python crawl.py` will crawl the
real configured domains — no code changes needed.

## Tests

```bash
pytest tests/ -v
```

23 tests covering:
- `test_parsers.py` — generic extraction, boilerplate stripping, link
  extraction, registry domain dispatch, and site-specific overrides
  (Reuters container preference + fallback, MarketWatch title cleanup)
- `test_frontier.py` — domain restriction, dedup, BFS ordering,
  thread-safety under concurrency
- `test_rate_limiter.py` — minimum inter-request gap, per-domain independence
- `test_robots.py` — allow/disallow rules, safe default when unreachable
- `test_storage.py` — insert, duplicate-URL rejection, visited-URL
  tracking, and that the reserved Phase 2/5 tables exist but stay empty

## Design notes for Phase 2

- Phase 2's index builder should depend on `storage.get_storage()` /
  `BaseStorage.get_all_articles()` to read the corpus -- the same
  abstraction the crawler already writes through.
- The `terms` / `posting_lists` / `document_stats` tables in
  `storage/schema.sql` are ready to be populated; no schema changes
  should be needed to build the inverted index and BM25 stats into them.
- `config/search.py` is the intended home for BM25 params (`k1`, `b`),
  tokenizer choice, stopword list path, and index-build batch size.

---

# Phase 2 -- Search Engine Core

## What's new

```
financial_search_engine/
├── config/search.py                  # now filled in: BM25 k1/b, tokenizer, batch size
├── build_index.py                      # CLI -> python build_index.py
├── search.py                             # CLI entry point -> python search.py
├── indexing/
│   ├── stopwords.py                        # ~150 English function words
│   ├── stemmer.py                            # Porter stemmer, from scratch
│   ├── preprocessor.py                         # lowercase -> tokenize -> stopwords -> stem
│   ├── index_builder.py                          # builds terms/posting_lists/document_stats
│   ├── bm25.py                                     # BM25 scoring function
│   └── query_processor.py                            # query -> ranked results
├── storage/
│   ├── base_storage.py       # extended: clear_search_index, insert_term,
│   │                           insert_posting, insert_document_stats,
│   │                           get_term_id, get_postings_for_term,
│   │                           get_document_length, get_corpus_stats,
│   │                           get_articles_by_ids, index_is_built
│   └── sqlite_storage.py     # SQLite implementations of all of the above
└── tests/                    # 27 new tests (50 total, all passing)
```

## Text preprocessing (`indexing/preprocessor.py`)

Pipeline: **lowercase -> tokenize -> drop stopwords -> drop short tokens
-> stem**. Tokenizing keeps a single internal apostrophe attached to a
word (`"Fed's"`, `"wasn't"`) instead of splitting it, and drops pure
punctuation/numbers -- a ticker like "3.5%" contributes no numeric noise
to the index. The same `preprocess()` function is used for both
document indexing and query processing, so terms are guaranteed to be
comparable.

**The stemmer is a from-scratch implementation of the classic Porter
algorithm** (`indexing/stemmer.py`) -- no NLTK dependency. It's verified
against the **official 42,603-word reference test vocabulary**
(`voc.txt`/`output.txt`, distributed on the algorithm's home page at
tartarus.org/~martin/PorterStemmer/): **100% match, 0 failures**
(`tests/test_stemmer.py` checks a curated sample of that verified
output). The tricky part of a correct Porter implementation is that
each step's rule groups (e.g. `-ement`/`-ment`/`-ent`) must stop at the
*first* matching suffix and not fall through to a shorter one if that
suffix's length condition fails -- getting this wrong silently
over-stems words like "argument" -> "argum". This implementation
handles that correctly.

## Inverted index (`indexing/index_builder.py`)

`python build_index.py` (or automatically the first time `python
search.py` runs against an un-indexed database) does a full rebuild:
tokenizes every article's title + body, accumulates term frequencies
and document lengths in memory, then writes `terms` (vocabulary +
document frequency), `posting_lists` (term -> article -> term
frequency), and `document_stats` (per-article length) in batched
transactions (`INDEX_BUILD_BATCH_SIZE`). Incremental (append-only)
indexing is a Phase 4 concern -- Phase 2 only needs a correct index.

## BM25 ranking (`indexing/bm25.py`)

Standard Okapi BM25 with the modern non-negative IDF variant (`ln((N -
df + 0.5)/(df + 0.5) + 1)` -- the `+1` keeps IDF from going negative for
terms that appear in more than half the corpus, unlike the original
1976 Robertson-Sparck Jones formula). `k1` and `b` are configurable in
`config/search.py` (defaults: `k1=1.5`, `b=0.75`, standard textbook
values).

## Query processor (`indexing/query_processor.py`)

Preprocesses the query with the same pipeline as indexing, looks up
each unique query term's posting list, accumulates each matching
document's BM25 score, sorts descending, and returns the top-k with
title/source/date/url/snippet.

## Running it

```bash
python crawl.py          # Phase 1: populate data/news.db
python build_index.py    # Phase 2: build the inverted index
python search.py         # Phase 2: interactive search
python search.py --query "Tesla earnings" --top-k 5   # one-shot
```

Example (against the fixture site used to verify the pipeline in this
sandbox -- see the Phase 1 note above on why):

```
Query: Federal Reserve rate

1.
127.0.0.1
Score: 3.5052
Date: 2026-07-08T11:30:00Z
URL: http://127.0.0.1:8899/article2.html

The Federal Reserve signaled on Wednesday that it would likely pause
further interest rate hikes as inflation continues to cool...
```

**On your own machine**, after running `python crawl.py` against the
real configured domains, `python search.py` searches that real corpus
-- no code changes needed.

## Tests

```bash
pytest tests/ -v
```

50 tests total (23 from Phase 1 + 27 new):
- `test_stemmer.py` -- curated pairs verified against the official
  Porter reference vocabulary (full 42,603-word suite passes 100%
  offline, outside this test file)
- `test_preprocessor.py` -- tokenization, apostrophe handling, stopword
  removal, short-token filtering, full pipeline
- `test_index_builder.py` -- terms/postings/document_stats population,
  term-frequency counting, rebuild-clears-old-index
- `test_bm25.py` -- IDF monotonicity and non-negativity, TF saturation,
  length normalization
- `test_query_processor.py` -- ranking order, empty/unmatched queries,
  top-k limiting, result shape

## Design notes for Phase 3

- `QueryProcessor.search()` already returns exactly the shape a
  `/search` JSON endpoint needs (`article_id`, `score`, `title`,
  `source`, `publication_date`, `url`, `snippet`) -- FastAPI should be
  able to wrap it directly with minimal translation.
- `storage.get_storage()` / `QueryProcessor` / `IndexBuilder` are all
  constructed from a `BaseStorage`, so the API layer can hold one
  process-wide storage instance and share it across requests.
- Index build is currently synchronous and CLI-driven
  (`build_index.py`); the API will need to decide whether to build on
  startup, on a schedule, or expose an admin endpoint for it.

---

# Phase 3 — Search API & Frontend

Goal: turn the Phase 2 search engine into a usable web application --
a FastAPI backend over HTTP, and a React frontend on top of it.

## Backend (`api/`, `run_api.py`)

- **`api/main.py`** -- FastAPI app with two routes:
  - `GET /search?q=...&top_k=...` -- validates `q` (1-200 chars,
    required, rejected if blank after stripping) and `top_k` (1-50,
    default from `config.DEFAULT_TOP_K`), then delegates straight to
    the existing `QueryProcessor.search()` and wraps the result in
    `{query, total_results, results}`. Returns `503` if no articles
    are indexed yet (not `200` with an empty list -- that's reserved
    for a real unmatched query) and `422` with `{"detail": "..."}` for
    validation failures.
  - `GET /health` -- `{status, articles_indexed, index_ready}`, so the
    frontend (or a probe) can tell "backend up, but nothing crawled
    yet" apart from "backend down."
  - One `BaseStorage` instance is created at startup (FastAPI
    `lifespan`) and shared across requests, per the note above. If the
    database has articles but no index yet, the API builds it once on
    startup, same as `search.py`'s CLI behavior.
- **`api/schemas.py`** -- Pydantic response models (`SearchResult`,
  `SearchResponse`, `HealthResponse`, `ErrorResponse`) for request
  validation and the auto-generated OpenAPI schema at `/docs`.
- **`config/api.py`** -- host/port, CORS origins (Vite's `5173` and
  CRA's `3000` by default), and the query/`top_k` bounds enforced on
  the route.
- CORS is enabled for the configured origins so the React dev server
  can call the API directly; GET-only, since this API has no mutating
  endpoints.

Run it:

```bash
pip install -r requirements.txt   # adds fastapi, uvicorn, httpx
python run_api.py                 # http://0.0.0.0:8000
```

```bash
curl "http://127.0.0.1:8000/search?q=Federal+Reserve+rate"
curl "http://127.0.0.1:8000/health"
```

Interactive API docs: `http://127.0.0.1:8000/docs`.

## Frontend (`frontend/`)

React + Vite. Trading-terminal visual direction (dark surface, amber
signal color, monospace for data/scores, serif for headlines) -- fits
a financial-news product without leaning on generic AI-tool defaults.

- **`src/App.jsx`** -- owns search state (`idle` / `loading` / `done` /
  `error`) and calls the backend through `src/api.js`.
- **`src/api.js`** -- fetches `/search`, throws `SearchError` with the
  backend's `detail` message on non-2xx so the UI can show it.
- **`src/components/SearchBar.jsx`** -- controlled input + submit.
- **`src/components/ResultsList.jsx`** -- renders the idle / loading /
  error / empty / results states described above.
- **`src/components/ResultCard.jsx`** + **`ScoreBar.jsx`** -- one
  result: rank, source, date, title (links out), snippet, URL, and a
  signal bar showing BM25 score normalized against the top result in
  the current result set (the recurring visual motif).
- **`vite.config.js`** -- dev server proxies `/search` and `/health`
  to `http://127.0.0.1:8000`, so the frontend calls relative paths and
  needs no configuration to talk to `run_api.py` on its default port.

Run it (with the backend already running in another terminal):

```bash
cd frontend
npm install
npm start   # http://127.0.0.1:5173
```

## Tests

```bash
pytest tests/ -v
```

61 tests total (50 from Phases 1-2 + 11 new in `tests/test_api.py`):
health with/without an indexed corpus, ranked results and result-shape
parity with `QueryProcessor`, `top_k` limiting, unmatched queries,
missing/blank/oversized `q`, out-of-range `top_k`, and the
no-articles-indexed `503` path. Each test spins up its own temp SQLite
DB via `monkeypatch` on `config.DATABASE_PATH` -- `data/news.db` is
never touched by the suite.

**Verification performed:**
- 61/61 unit tests pass.
- End-to-end: started `run_api.py` against the real `data/news.db`
  (3 fixture articles from Phase 1/2), confirmed `/health` and
  `/search` over `curl`, confirmed CORS preflight succeeds for the
  Vite origin, then started the Vite dev server and confirmed
  `curl http://127.0.0.1:5173/search?q=...` returns the same ranked
  result through the proxy -- the full path a browser would take.
- `npm run build` succeeds (production bundle, no errors).

---

# Phase 4 — Performance & Search Enhancements

Five additions: incremental indexing, trie autocomplete, an LRU query
cache, a UI pass (rebrand, latency/cache visibility, no-results state),
and a real-sources check.

## 1. Incremental indexing (`indexing/index_builder.py`)

`IndexBuilder.index_article(article_id, title, body_text)` adds ONE
article's postings/term rows/doc-stats without touching any other
document -- "update posting lists," not "rebuild entire index." It's
idempotent (a second call on an already-indexed `article_id` is a
no-op) and thread-safe:

- `storage.get_or_create_term_id()` closes a real race: the crawler
  calls `index_article()` from several worker threads at once, and two
  threads seeing the same brand-new term at the same time must not
  both try to `INSERT` it (would violate `terms.term`'s UNIQUE
  constraint). The old get-then-insert pattern raced; this method
  finds-or-inserts atomically under one lock and commits its own
  insert immediately.
- `IndexBuilder` holds its own lock around the whole per-article
  operation (tokenize → write postings → commit) so one thread's
  open-but-uncommitted SQLite transaction can never block another
  thread's connection. This was a real bug I hit and fixed during
  testing (see `test_index_article_under_concurrent_crawler_threads`)
  -- worth knowing about if you extend this further, since it's the
  kind of thing that only shows up under actual concurrent load, not
  in a quick manual test.

**`crawler/crawler.py`** now indexes each article immediately after
`save_article()` succeeds -- crawling and indexing happen in the same
pass, no separate `build_index.py` run required.

**`build_index.py`** defaults to an incremental catch-up (indexes only
articles missing `document_stats`, e.g. from before this wiring
existed); pass `--rebuild` for the old full-rebuild behavior, still
needed after changing tokenization/stemming rules.

## 2. Trie-based autocomplete (`indexing/autocomplete.py`, `GET /autocomplete`)

A character-trie over word-boundary-aligned phrases (1 to
`AUTOCOMPLETE_MAX_PHRASE_WORDS`, default 4) pulled from article
titles, so `"Tes"` completes to `"Tesla"`, `"Tesla earnings"`, etc. --
whole phrases, not just single-word completions. Ranked by how many
titles contributed each phrase, tied broken alphabetically. Built once
at API startup from `storage.get_all_articles()`'s titles; see
staleness handling below for how it stays current.

## 3. LRU query cache (`indexing/query_cache.py`)

A hand-rolled `OrderedDict`-based LRU (not `functools.lru_cache`) so
it's inspectable -- `/health` reports size/hits/misses/hit_rate -- and
clearable on demand. `/search` reports `cache_hit` and `latency_ms` per
request; a repeat query is measurably faster (0.48ms vs cold ~3ms
against the real seeded data below).

**Staleness handling for both 2 and 3:** the crawler runs as its own
process and now indexes as it goes. A long-running API process's
cache and autocomplete trie can go stale mid-run if the crawler adds
articles while it's up. `_refresh_if_stale()` in `api/main.py` checks
`storage.article_count()` (a cheap `COUNT(*)`) on every `/search` and
`/autocomplete` request; the moment it changes, the autocomplete trie
is rebuilt and the query cache is cleared. Covered by
`test_new_article_is_searchable_and_autocompletable_without_restart`.

## 4. UI pass (`frontend/`)

- Rebrand: Ledger → **FinSeek**, with a small SVG logo/favicon (a
  magnifying glass with a mini bar-chart inside its lens -- keeps the
  trading-terminal motif from Phase 3).
- `SearchBar` now debounces (150ms) and shows a live autocomplete
  dropdown from `/autocomplete`, with arrow-key navigation, Enter to
  select, click-outside to close.
- Results header shows `latency_ms` and a `cache_hit` badge per
  search.
- Loading state is now a small three-bar "ticker" animation instead of
  a generic spinner.
- Empty results get a dedicated illustrated "No results found" state
  (icon + hint) instead of reusing the generic idle-state copy.

## 5. Real sources

The crawler config already targeted real domains (`config/crawler.py`:
Reuters, CNBC, MarketWatch, Yahoo Finance, Bloomberg, each with its own
parser in `crawler/parsers/`) -- the `127.0.0.1` URLs in `data/news.db`
were just local test-fixture data, not a real limitation in the code.

I can't run `crawl.py` against the live internet from this sandbox
(its network egress is locked to package registries only), so instead
I checked reachability directly:

- **Reuters and CNBC blocked the request outright** (bot detection /
  site-blocked), even for a single manual fetch. That's a real signal
  worth knowing before you rely on them: a plain `requests`-based
  crawler will likely need to work harder here (headers, backoff,
  possibly still blocked by Cloudflare-style protection), independent
  of anything in this codebase.
- **Yahoo Finance was reachable** and returned full real article
  content and structure.
- I didn't get a direct fetch test through for MarketWatch/Bloomberg
  in the time I had -- worth a quick check on your end before
  depending on them.

I rebuilt `data/news.db` with two real, verified Yahoo Finance articles
(real titles/URLs/sources/publication dates) run through the actual
`save_article` → `index_article` pipeline, replacing the `127.0.0.1`
fixtures. Article bodies are short original summaries rather than
verbatim article text -- copyright limits what I can store or
reproduce, even in a project's own local database.

## Tests

```bash
pytest tests/ -v
```

101 tests total (61 from Phases 1-3 + 40 new): incremental indexing
correctness/idempotency/concurrency (`test_index_builder.py`,
`test_storage.py`), the crawler's indexing wiring
(`test_crawler.py`), the autocomplete trie (`test_autocomplete.py`),
the LRU cache including concurrent access
(`test_query_cache.py`), and the new API surface -- `/autocomplete`,
cache visibility, latency fields, staleness refresh
(`test_api.py`).

**Verification performed:**
- 101/101 unit tests pass, including a concurrency test that
  simulates 12 crawler worker threads indexing different articles at
  once (the scenario that exposed the SQLite locking bug above).
- Live end-to-end against the real, real-source-seeded `data/news.db`:
  `/health`, `/search` (with cache hit/miss and latency), and
  `/autocomplete` all verified over `curl`, plus the full Vite → API
  proxy path.
- `npm run build` succeeds.

**Please verify:**
1. `pytest tests/ -v` -- should show 101 passed.
2. `python run_api.py`, then:
   - `curl "http://127.0.0.1:8000/search?q=tech+stock+insiders"` twice --
     second call should show `"cache_hit": true` and lower `latency_ms`.
   - `curl "http://127.0.0.1:8000/autocomplete?prefix=Wall"`.
3. `cd frontend && npm install && npm start`, open `http://127.0.0.1:5173`,
   try the autocomplete dropdown (type "Wall" or "tech"), and check the
   latency/cache badge after a repeat search.
4. If you want to actually crawl live sources: `python crawl.py` on
   your own machine (full internet access), then confirm articles show
   up in `/search` without running `build_index.py` separately.
5. Skim `indexing/index_builder.py`'s `index_article`/lock comments if
   you want the concurrency-bug story, and `README`'s "Real sources"
   note above before leaning on Reuters/CNBC specifically.

Let me know how it looks, and what's next.
