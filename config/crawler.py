"""
Crawl-scope and networking configuration: what to crawl, how wide, how
fast, and how politely.
"""

# Only URLs whose netloc ends with one of these domains will be crawled.
# Add/remove domains here to control crawl scope.
ALLOWED_DOMAINS = [
    "reuters.com",
    "cnbc.com",
    "marketwatch.com",
    "finance.yahoo.com",
    "bloomberg.com",
]

# Starting points for the BFS crawl. Every domain in ALLOWED_DOMAINS needs
# a seed here - a domain with no seed of its own only gets crawled if some
# other seed happens to link to it, which for these five news sites never
# happens (they don't link across to each other's articles).
SEED_URLS = [
    "https://www.reuters.com/business/finance/",
    "https://www.cnbc.com/finance/",
    "https://www.marketwatch.com/",
    "https://finance.yahoo.com/",
    "https://www.bloomberg.com/markets",
]

MAX_PAGES = 200             # Stop crawling after this many pages are fetched
NUM_THREADS = 4              # Worker threads pulling from the frontier
REQUEST_TIMEOUT = 10          # Seconds before a single request gives up
RATE_LIMIT_SECONDS = 2.0       # Minimum delay between two requests to the same domain
MAX_RETRIES = 2                 # Retries per URL on transient failure
MIN_BODY_LENGTH = 200             # Discard parsed "articles" shorter than this (boilerplate filter)

USER_AGENT = "FinancialNewsBot/1.0 (+https://example.com/bot-info; research crawler)"
