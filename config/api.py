"""
API configuration (Phase 3): FastAPI server settings.
"""

API_HOST = "0.0.0.0"
API_PORT = 8000

# CORS: the React dev server runs on 5173 (Vite) / 3000 (CRA) by default.
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

# Query validation
MIN_QUERY_LENGTH = 1
MAX_QUERY_LENGTH = 200
MAX_TOP_K = 50

# Phase 4: LRU query cache and autocomplete.
QUERY_CACHE_MAXSIZE = 256
AUTOCOMPLETE_MAX_PHRASE_WORDS = 4
AUTOCOMPLETE_DEFAULT_LIMIT = 6
AUTOCOMPLETE_MAX_LIMIT = 20
MIN_PREFIX_LENGTH = 1
MAX_PREFIX_LENGTH = 100
