# FinSeek — Financial News Search Engine

FinSeek is a full-stack search engine built specifically for financial news. It crawls financial news sources, discovers and parses articles, stores them in SQLite, incrementally builds an inverted index, ranks search results using BM25, and exposes the search engine through a FastAPI backend and React frontend.

The project implements the core components of a traditional search engine from scratch, including multithreaded web crawling, URL frontier management, `robots.txt` compliance, source-specific parsing, inverted indexing, BM25 ranking, query caching, and trie-based autocomplete.

---

## Features

### Web Crawling

- Multithreaded BFS crawler
- Thread-safe URL frontier
- URL deduplication
- Domain-restricted crawling
- `robots.txt` compliance
- Per-domain rate limiting
- Request retries and timeouts
- URL classification into article, category, and ignored pages
- Article discovery from financial news pages
- Source-specific article parsers
- Duplicate article prevention
- Boilerplate and incomplete-page filtering

### Search Engine

- Custom inverted index
- Posting lists with term frequencies
- Document-length statistics
- BM25 relevance ranking
- Shared document/query preprocessing pipeline
- Stopword removal
- Porter stemming
- Incremental article indexing
- Full index rebuild support
- Relevant snippet generation

### Performance

- Incremental indexing during crawling
- Thread-safe concurrent indexing
- LRU query cache
- Cache hit/miss statistics
- Search latency measurement
- Automatic cache invalidation when the corpus changes

### Autocomplete

- Trie-based prefix search
- Multi-word phrase suggestions
- Suggestions extracted from article titles
- Frequency-based suggestion ranking
- Automatic trie refresh when new articles are crawled

### Backend

- FastAPI REST API
- Pydantic response validation
- Search endpoint
- Autocomplete endpoint
- Health endpoint
- Query validation
- CORS support
- Automatic index initialization
- OpenAPI / Swagger documentation

### Frontend

- React + Vite
- Financial terminal-inspired dark interface
- Search result cards
- Clickable article links
- Source and publication-date metadata
- BM25 relevance scores
- Search latency display
- Cache-hit indicator
- Debounced autocomplete
- Keyboard navigation for suggestions
- Loading state
- Empty-results state
- Responsive UI

---

## Architecture

```text
                  Financial News Sources
                           │
                           ▼
                 Multithreaded Crawler
                           │
                ┌──────────┴──────────┐
                │                     │
                ▼                     ▼
          robots.txt              Rate Limiter
                │                     │
                └──────────┬──────────┘
                           │
                           ▼
                    URL Classifier
                           │
             ┌─────────────┼─────────────┐
             │             │             │
             ▼             ▼             ▼
          ARTICLE       CATEGORY       IGNORE
             │             │
             │             ▼
             │       Link Discovery
             │             │
             │             ▼
             │        URL Frontier
             │
             ▼
      Source-Specific Parser
             │
             ▼
       Article Validation
             │
             ▼
       SQLite Document Store
             │
             ▼
      Incremental Index Builder
             │
       ┌─────┴─────────────┐
       │                   │
       ▼                   ▼
    Terms              Posting Lists
       │                   │
       └─────────┬─────────┘
                 │
                 ▼
           BM25 Ranker
                 │
        ┌────────┴────────┐
        │                 │
        ▼                 ▼
    LRU Cache       Snippet Generator
        │                 │
        └────────┬────────┘
                 │
                 ▼
             FastAPI
        ┌────────┼────────┐
        │        │        │
        ▼        ▼        ▼
     Search  Autocomplete Health
        │        │
        └────┬───┘
             │
             ▼
        React + Vite
             │
             ▼
           FinSeek
```

---

## Project Structure

```text
financial_search_engine/
│
├── api/
│   ├── __init__.py
│   ├── main.py
│   └── schemas.py
│
├── config/
│   ├── __init__.py
│   ├── api.py
│   ├── base.py
│   ├── crawler.py
│   ├── database.py
│   ├── logging.py
│   └── search.py
│
├── crawler/
│   ├── parsers/
│   │   ├── __init__.py
│   │   ├── base_parser.py
│   │   ├── bloomberg_parser.py
│   │   ├── cnbc_parser.py
│   │   ├── default_parser.py
│   │   ├── marketwatch_parser.py
│   │   ├── registry.py
│   │   ├── reuters_parser.py
│   │   └── yahoo_parser.py
│   │
│   ├── __init__.py
│   ├── crawler.py
│   ├── fetcher.py
│   ├── frontier.py
│   ├── robots.py
│   └── url_classifier.py
│
├── indexing/
│   ├── __init__.py
│   ├── autocomplete.py
│   ├── bm25.py
│   ├── index_builder.py
│   ├── preprocessor.py
│   ├── query_cache.py
│   ├── query_processor.py
│   ├── stemmer.py
│   └── stopwords.py
│
├── storage/
│   ├── __init__.py
│   ├── base_storage.py
│   ├── schema.sql
│   └── sqlite_storage.py
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── App.jsx
│   │   ├── api.js
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.js
│
├── fixture_site/
│
├── tests/
│
├── build_index.py
├── crawl.py
├── logger_config.py
├── requirements.txt
├── run_api.py
├── search.py
└── README.md
```

---

## Tech Stack

### Backend

- Python
- FastAPI
- Uvicorn
- Pydantic
- SQLite

### Crawling & Parsing

- Requests
- BeautifulSoup
- Python threading / concurrent execution

### Search

- Custom inverted index
- Okapi BM25
- Custom Porter stemmer
- Trie
- LRU cache

### Frontend

- React
- Vite
- JavaScript
- CSS

### Testing

- Pytest

---

# Getting Started

## Prerequisites

Make sure you have installed:

- Python 3.10+
- Node.js
- npm
- Git

Clone the repository:

```bash
git clone https://github.com/axt-22/finseek.git
cd finseek
```

---

## 1. Python Environment

Create a virtual environment:

### Windows

```bash
python -m venv .venv
.venv\Scripts\activate
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install Python dependencies:

```bash
pip install -r requirements.txt
```

---

# Running FinSeek

FinSeek consists of three main runtime components:

1. Crawler
2. Backend API
3. Frontend

For a full local setup, run each component from a separate terminal.

---

## 1. Run the Crawler

From the project root:

```bash
python crawl.py
```

The crawler uses the sources configured in:

```text
config/crawler.py
```

The default configuration includes financial news domains such as:

- Reuters
- CNBC
- MarketWatch
- Yahoo Finance
- Bloomberg

The crawler:

1. Initializes the URL frontier.
2. Checks `robots.txt`.
3. Fetches allowed pages with per-domain rate limiting.
4. Classifies URLs as article, category, or ignored pages.
5. Discovers article URLs from category pages.
6. Parses articles using source-specific parsers.
7. Validates extracted article data.
8. Stores new articles in SQLite.
9. Incrementally indexes newly stored articles.

Crawler behavior can be overridden through CLI arguments:

```bash
python crawl.py --max-pages 50 --threads 4 --rate-limit 2.0
```

You can also provide custom seed URLs:

```bash
python crawl.py --seed-urls https://finance.yahoo.com/news/
```

The generated SQLite database is stored locally under:

```text
data/news.db
```

The database is a runtime artifact and is not committed to Git.

> Some financial news websites restrict automated crawling through `robots.txt`, anti-bot systems, or dynamically rendered pages. FinSeek respects `robots.txt` and skips sources that explicitly disallow crawling.

---

## 2. Run the Backend

Open a second terminal.

Activate the Python virtual environment and run:

```bash
python run_api.py
```

The FastAPI server starts on:

```text
http://127.0.0.1:8000
```

Interactive Swagger documentation is available at:

```text
http://127.0.0.1:8000/docs
```

The API automatically uses the existing search index. Articles crawled by the current pipeline are incrementally indexed as they are stored.

---

## 3. Run the Frontend

Open a third terminal.

Navigate to the frontend:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the Vite development server:

```bash
npm run dev
```

Open:

```text
http://localhost:5173
```

The Vite development server proxies API requests to the FastAPI backend running on port `8000`.

---

# API

## Search

```http
GET /search
```

Parameters:

```text
q       Search query
top_k   Maximum number of results
```

Example:

```text
/search?q=Tesla&top_k=10
```

Example response:

```json
{
  "query": "Tesla",
  "total_results": 2,
  "results": [
    {
      "article_id": 1,
      "score": 3.51,
      "title": "Tesla shares rise after earnings report",
      "source": "finance.yahoo.com",
      "publication_date": "2026-07-16T12:00:00Z",
      "url": "https://finance.yahoo.com/...",
      "snippet": "Tesla shares moved higher following..."
    }
  ],
  "cache_hit": false,
  "latency_ms": 3.2
}
```

Repeating the same query may be served from the LRU query cache.

---

## Autocomplete

```http
GET /autocomplete
```

Parameters:

```text
prefix
limit
```

Example:

```text
/autocomplete?prefix=Trum&limit=5
```

Example response:

```json
{
  "prefix": "Trum",
  "suggestions": [
    "Trump",
    "Trump Media",
    "Trump Media to sell"
  ]
}
```

Autocomplete suggestions are backed by a trie constructed from indexed article titles.

---

## Health

```http
GET /health
```

Example response:

```json
{
  "status": "ok",
  "articles_indexed": 100,
  "index_ready": true,
  "cache": {
    "size": 5,
    "maxsize": 128,
    "hits": 10,
    "misses": 5,
    "hit_rate": 0.67
  },
  "autocomplete_vocabulary": 350
}
```

---

# Search Pipeline

A query passes through the following pipeline:

```text
User Query
    │
    ▼
Query Preprocessing
    │
    ├── Lowercasing
    ├── Tokenization
    ├── Stopword Removal
    └── Porter Stemming
    │
    ▼
Inverted Index Lookup
    │
    ▼
Posting Lists
    │
    ▼
BM25 Scoring
    │
    ▼
Ranked Documents
    │
    ▼
Snippet Generation
    │
    ▼
LRU Query Cache
    │
    ▼
FastAPI Response
    │
    ▼
React UI
```

The same preprocessing pipeline is used during document indexing and query processing to ensure consistent term representation.

---

# BM25 Ranking

FinSeek uses Okapi BM25 to rank documents based on query relevance.

The implementation considers:

- Term frequency within each document
- Document frequency across the corpus
- Document length
- Average corpus document length

The BM25 parameters are configurable through:

```text
config/search.py
```

Default values:

```text
k1 = 1.5
b  = 0.75
```

FinSeek uses a non-negative IDF variant to prevent very common terms from producing negative relevance contributions.

---

# Inverted Index

Instead of scanning every article for every search query, FinSeek maintains an inverted index.

Conceptually:

```text
inflation
    ├── Article 2 → TF: 5
    ├── Article 8 → TF: 2
    └── Article 10 → TF: 7

tesla
    ├── Article 1 → TF: 6
    └── Article 12 → TF: 3
```

The SQLite-backed search index stores:

- Terms
- Document frequencies
- Posting lists
- Term frequencies
- Document-length statistics

This allows the query processor to retrieve candidate documents without scanning the complete article corpus.

---

# Incremental Indexing

Newly crawled articles are indexed immediately after they are successfully stored.

The pipeline is:

```text
Crawl Article
     │
     ▼
Parse & Validate
     │
     ▼
Store Article
     │
     ▼
Incremental Index Update
     │
     ▼
Immediately Searchable
```

This avoids rebuilding the complete inverted index whenever new articles are discovered.

A full rebuild remains available when required, for example after changing preprocessing or stemming rules:

```bash
python build_index.py --rebuild
```

---

# Concurrency

The crawler runs multiple worker threads concurrently.

The storage and indexing layers are designed to safely handle concurrent crawler activity while using SQLite.

Key considerations include:

- Thread-safe URL frontier
- URL deduplication
- Per-thread SQLite connections
- Serialized write operations where required
- SQLite WAL mode
- Busy timeout handling
- Thread-safe incremental index updates

This prevents concurrent crawler workers from corrupting the index or competing unsafely for SQLite write access.

---

# Query Cache

FinSeek includes an LRU cache for frequently repeated searches.

The cache:

- Stores recent query results
- Evicts least-recently-used entries
- Tracks hits and misses
- Exposes statistics through `/health`
- Reports cache status through `/search`

When the article corpus changes, stale cached results are automatically invalidated.

---

# Autocomplete

Autocomplete is implemented using a character trie.

During API startup, phrases derived from article titles are inserted into the trie.

For example:

```text
Trump
Trump Media
Trump Media to sell
```

A prefix query such as:

```text
Trum
```

can therefore retrieve matching phrases efficiently.

When new articles are added, the API detects changes in the article count and refreshes the autocomplete index.

---

# Source-Specific Parsers

FinSeek uses a parser registry rather than a single hard-coded HTML parser.

Supported parser modules include:

```text
Reuters
CNBC
MarketWatch
Yahoo Finance
Bloomberg
```

Each parser implements a common interface for extracting:

- Title
- Publication date
- Article body
- Source
- Links

A generic fallback parser handles pages without a dedicated source-specific implementation.

Adding support for another source requires implementing a parser and registering it without changing the crawler architecture.

---

# Testing

Run the Python test suite from the project root:

```bash
pytest tests/ -v
```

The test suite covers major components including:

- URL frontier
- BFS ordering
- URL deduplication
- Thread safety
- Rate limiting
- `robots.txt`
- Article parsers
- SQLite storage
- Text preprocessing
- Porter stemming
- Inverted index construction
- BM25 scoring
- Query processing
- Incremental indexing
- Concurrent indexing
- LRU query cache
- Trie autocomplete
- FastAPI endpoints

To verify the frontend production build:

```bash
cd frontend
npm run build
```

---

# Local Fixture Site

The repository includes:

```text
fixture_site/
```

This provides a deterministic local news site for crawler and end-to-end testing without relying on external websites.

It is useful for testing:

- URL discovery
- `robots.txt`
- Parsing
- Boilerplate filtering
- Storage
- Indexing

A local HTTP server can be started from the fixture directory using Python's built-in HTTP server:

```bash
cd fixture_site
python -m http.server 8899
```

Then, from another terminal at the project root:

```bash
python crawl.py \
  --seed-urls http://127.0.0.1:8899/index.html \
  --allowed-domains 127.0.0.1 \
  --max-pages 20 \
  --threads 4
```

On Windows Command Prompt, run the crawler command on one line:

```bash
python crawl.py --seed-urls http://127.0.0.1:8899/index.html --allowed-domains 127.0.0.1 --max-pages 20 --threads 4
```

---

# Design Decisions

### Why an inverted index?

Scanning every stored article for every query scales linearly with corpus size. An inverted index maps terms directly to matching documents, dramatically reducing query-time work.

### Why BM25?

BM25 improves on basic TF-IDF by accounting for term-frequency saturation and document-length normalization. It remains a strong baseline for lexical information retrieval.

### Why BFS crawling?

BFS provides predictable exploration from seed URLs and works naturally with a shared URL frontier while avoiding deep traversal into a single branch of a website.

### Why SQLite?

SQLite keeps the project self-contained and easy to run locally while still supporting relational storage and persistent indexing. The storage layer is abstracted behind `BaseStorage`, allowing a different database backend to be introduced later.

### Why source-specific parsers?

Financial news websites use different HTML structures. A parser registry allows each source to have specialized extraction logic while preserving a shared crawler interface.

### Why incremental indexing?

Financial news changes continuously. Rebuilding the entire index whenever a new article arrives would be unnecessarily expensive. Incremental indexing allows newly crawled articles to become searchable immediately.

---

# Current Limitations

FinSeek is designed as a standalone search-engine implementation and currently has several intentional limitations:

- Search results currently return a configurable top-k result set without UI pagination.
- Some financial news websites restrict automated crawling.
- Dynamic JavaScript-rendered websites may require additional source-specific ingestion strategies.
- The search index is stored in a single SQLite database rather than distributed across shards.
- Ranking is lexical BM25 and does not currently include semantic/vector retrieval.

---

# Future Improvements

Potential extensions include:

- Search-result pagination
- Additional financial news source adapters
- Index compression
- Distributed index sharding
- Parallel index construction
- Query spell correction
- Named-entity and ticker-aware search
- Hybrid lexical and semantic retrieval
- PageRank or source-authority signals
- Production deployment with a larger persistent datastore

---

# License

This project is intended for educational and portfolio purposes.

Article content belongs to the respective publishers and news sources. FinSeek is designed to respect website crawling policies and `robots.txt` directives.