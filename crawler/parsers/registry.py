"""
Parser registry: maps a domain to the parser class that knows its quirks.

Adding a new source is just:
    1. Write a subclass in a new file (usually of DefaultParser).
    2. Add one line to PARSER_REGISTRY below.
No crawler or storage code changes needed - this is the plug-and-play
point the rest of the system depends on.
"""
from urllib.parse import urlparse

from crawler.parsers.base_parser import BaseParser
from crawler.parsers.bloomberg_parser import BloombergParser
from crawler.parsers.cnbc_parser import CNBCParser
from crawler.parsers.default_parser import DefaultParser
from crawler.parsers.marketwatch_parser import MarketWatchParser
from crawler.parsers.reuters_parser import ReutersParser
from crawler.parsers.yahoo_parser import YahooParser

PARSER_REGISTRY = {
    "reuters.com": ReutersParser,
    "cnbc.com": CNBCParser,
    "finance.yahoo.com": YahooParser,
    "marketwatch.com": MarketWatchParser,
    "bloomberg.com": BloombergParser,
}


def _domain_of(url: str) -> str:
    netloc = urlparse(url).netloc.lower()
    netloc = netloc.split(":")[0]
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


def get_parser(url: str) -> BaseParser:
    """Return the right parser instance for a URL: a registered
    site-specific parser if the domain matches one, otherwise the
    generic DefaultParser."""
    domain = _domain_of(url)
    for known_domain, parser_cls in PARSER_REGISTRY.items():
        if domain == known_domain or domain.endswith("." + known_domain):
            return parser_cls()
    return DefaultParser()
