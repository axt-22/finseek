"""
URL classification for the link-discovery stage (Phase 5).

Real news sites mix several kinds of page under the same allowed domain:
individual articles, section/category index pages, and a long tail of
navigation/utility pages (search, login, tag clouds, ticker quote pages,
video hubs, ...) that are neither. Feeding all of those into the parser
is what made the Phase 4 crawler try to parse category pages as articles.

This module only classifies URLs - it doesn't fetch, parse, or store
anything, and it doesn't change how the crawler, parsers, frontier, or
storage work. CrawlerManager uses the classification to decide:
  - whether a page's HTML should be run through a parser and stored, and
  - which links discovered on that page are worth enqueueing at all.

Three outcomes:
  ARTICLE  - looks like an individual news story. Parse it and store it
             if it passes the usual quality gates.
  CATEGORY - looks like a section/index/listing page. Fetch it for link
             discovery only; never parsed or stored.
  IGNORE   - navigation, search, login/profile, tag, quote/ticker, video,
             or other utility page. Not fetched for parsing and not
             enqueued as a link from anywhere.

The site-specific patterns below only cover the five sources Phase 5
targets (Yahoo Finance, Reuters, CNBC, MarketWatch, Bloomberg), matching
config.ALLOWED_DOMAINS / the parser registry. Any other domain (e.g. the
"example.com" fixture used in tests, or a future source without a
dedicated parser) has no site-specific rules configured, so it falls
back to the crawler's original behaviour: treat it as an article and let
the title/date/body completeness check downstream be the safety net.
"""
import re
from urllib.parse import urlparse

ARTICLE = "article"
CATEGORY = "category"
IGNORE = "ignore"

# Utility/navigation page patterns that apply across every source,
# regardless of domain. Matched against the lowercased path + query
# string. Tune this list as new sources reveal new junk-URL shapes -
# nothing else in the crawler needs to change when it does.
GENERIC_IGNORE_PATTERNS = [re.compile(p) for p in [
    r"/(login|signin|sign-in|log-in|register|subscribe|subscription|myaccount|account)(/|$|\?|\.)",
    r"/search(/|$|\?)",
    r"[?&]s=",
    r"/(tag|tags|topic|topics)/",
    r"/(author|authors|contributor|contributors|profile|profiles)/",
    r"/(video|videos|podcast|podcasts|watch)/",
    r"/(newsletters?|rss|sitemap)(\.xml)?(/|$|\?)",
    r"/(watchlist|portfolio|screener)(/|$|\?)",
    r"/(privacy|terms|about-us|about|contact-us|contact|careers|advertise|help|faq)(/|$|\?)",
    r"/(live-updates|live-blog|livecoverage|markets-now)(/|$|\?)",
]]

# Patterns that identify an individual article page for each known
# source. If a URL matches none of these (and isn't ignored), it's
# treated as a category/index page for that source.
DOMAIN_ARTICLE_PATTERNS = {
    "reuters.com": [
        r"-\d{4}-\d{2}-\d{2}/?$",  # Reuters article slugs end in a publish date
    ],
    "cnbc.com": [
        r"/\d{4}/\d{2}/\d{2}/[^/]+\.html$",  # /YYYY/MM/DD/headline-slug.html
    ],
    "finance.yahoo.com": [
        # Current (2026) structure: article pages live under a section
        # path with an "article"/"articles" segment right before the
        # slug, e.g.:
        #   /markets/stocks/articles/3-dividend-stocks-buy-hold-161300771.html
        #   /economy/articles/dollar-general-ceo-exposes-bitter-013700778.html
        #   /sectors/energy/articles/warren-buffett-message-energy-prices-161700238.html
        #   /personal-finance/credit-cards/article/best-zero-percent-apr-credit-cards-202429925.html
        # (singular "article" under personal-finance, plural "articles"
        # elsewhere) - unlike the old /news/ scheme, the section prefix
        # varies, so the pattern only anchors on the article/slug/digits
        # suffix, not a fixed parent directory.
        r"/articles?/[^/]+-\d{6,}\.html/?$",
        # Older /news/ permalinks, still seen on some legacy links.
        r"/news/[^/]+-\d{6,}\.html/?$",
        r"/m/[0-9a-f-]{10,}/[^/]+\.html/?$",  # syndicated-content permalinks
    ],
    "marketwatch.com": [
        r"/story/[^/]+",
        r"/articles/[^/]+",
    ],
    "bloomberg.com": [
        r"/news/articles/[^/]+",
        r"/news/features/[^/]+",
    ],
}

# Extra, source-specific junk pages that the generic ignore list above
# doesn't know about (mostly ticker/quote/data pages, which look like
# "markets overview" content rather than news and aren't useful either
# as articles or as places to discover article links).
DOMAIN_IGNORE_PATTERNS = {
    "reuters.com": [
        r"/pf/",
        r"/brandfeature/",
        r"/pictures/",
    ],
    "cnbc.com": [
        r"/quotes/",
        r"/live-tv",
        r"/select/",
    ],
    "finance.yahoo.com": [
        r"/quote/",
        r"/screener",
        r"/calendar",
        r"/most-active",
        r"/gainers",
        r"/losers",
        r"/trending-tickers",
    ],
    "marketwatch.com": [
        r"/investing/(stock|fund|index|bond|future|currency)/",
        r"/tools/",
        r"/games/",
        r"/polls/",
    ],
    "bloomberg.com": [
        r"/quote/",
        r"/markets/stocks/",
        r"/professional/",
    ],
}
DOMAIN_IGNORE_PATTERNS = {
    domain: [re.compile(p) for p in patterns]
    for domain, patterns in DOMAIN_IGNORE_PATTERNS.items()
}
DOMAIN_ARTICLE_PATTERNS = {
    domain: [re.compile(p) for p in patterns]
    for domain, patterns in DOMAIN_ARTICLE_PATTERNS.items()
}

KNOWN_NEWS_DOMAINS = set(DOMAIN_ARTICLE_PATTERNS)


def _domain_of(url: str) -> str:
    netloc = urlparse(url).netloc.lower()
    netloc = netloc.split(":")[0]
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


def _matching_known_domain(domain: str):
    for known in KNOWN_NEWS_DOMAINS:
        if domain == known or domain.endswith("." + known):
            return known
    return None


def _path_only(url: str) -> str:
    return urlparse(url).path.lower()


def _path_and_query(url: str) -> str:
    parsed = urlparse(url)
    pq = parsed.path.lower()
    if parsed.query:
        pq += "?" + parsed.query.lower()
    return pq


def classify_url(url: str) -> str:
    """Classify a URL as ARTICLE, CATEGORY, or IGNORE. Pure/side-effect
    free - no network access, so it's cheap to call on every discovered
    link as well as on the URL about to be fetched."""
    path = _path_only(url)
    path_and_query = _path_and_query(url)

    # Generic ignore patterns include query-based checks (e.g. "?s="), so
    # they're matched against path+query. The structural article/category
    # patterns below are matched against the path alone: real-world links
    # often carry a tracking query string (?ncid=..., ?.tsrc=...) that
    # would otherwise defeat a pattern's trailing "$" anchor even though
    # the path itself is a perfectly ordinary article URL.
    if any(pattern.search(path_and_query) for pattern in GENERIC_IGNORE_PATTERNS):
        return IGNORE

    known = _matching_known_domain(_domain_of(url))
    if known is None:
        # No site-specific rules configured for this domain: preserve
        # the crawler's original behaviour of attempting to parse
        # everything as an article.
        return ARTICLE

    if any(pattern.search(path) for pattern in DOMAIN_IGNORE_PATTERNS.get(known, [])):
        return IGNORE

    if any(pattern.search(path) for pattern in DOMAIN_ARTICLE_PATTERNS.get(known, [])):
        return ARTICLE

    return CATEGORY
