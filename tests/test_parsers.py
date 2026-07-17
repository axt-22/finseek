import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawler.parsers import DefaultParser, get_parser
from crawler.parsers.cnbc_parser import CNBCParser
from crawler.parsers.marketwatch_parser import MarketWatchParser
from crawler.parsers.reuters_parser import ReutersParser
from crawler.parsers.yahoo_parser import YahooParser

SAMPLE_HTML = """
<html>
<head>
    <title>Fallback Title</title>
    <meta property="og:title" content="Tesla Reports Record Quarterly Earnings" />
    <meta property="article:published_time" content="2026-07-09T14:30:00Z" />
</head>
<body>
    <nav><a href="/nav-link">Nav</a></nav>
    <article>
        <h1>Tesla Reports Record Quarterly Earnings</h1>
        <p>Tesla Inc reported record quarterly earnings on Thursday, beating analyst
        expectations across the board.</p>
        <p>The electric vehicle maker posted revenue of $28 billion for the quarter,
        driven by strong deliveries in North America and China.</p>
        <script>console.log("tracking pixel");</script>
    </article>
    <footer>
        <p>Copyright footer text that should not appear in body.</p>
        <a href="https://www.reuters.com/markets/">Markets</a>
    </footer>
    <a href="https://www.cnbc.com/some-article/">Related</a>
    <a href="javascript:void(0)">Ignore me</a>
    <a href="mailto:test@example.com">Ignore me too</a>
</body>
</html>
"""

NO_META_HTML = """
<html>
<head><title>Simple Page Title</title></head>
<body>
    <p>Just a paragraph with no article tag or metadata at all, used to test
    fallback extraction behaviour end to end.</p>
</body>
</html>
"""

REUTERS_SPECIFIC_HTML = """
<html><head><meta property="og:title" content="Fed Holds Rates Steady" /></head>
<body>
<div data-testid="ArticleBody">
    <p>The Federal Reserve held interest rates steady on Wednesday, citing
    continued progress on inflation.</p>
    <p>Officials signaled openness to a cut later this year if data continues
    to cooperate.</p>
</div>
</body></html>
"""


# -- generic DefaultParser behaviour (via the base class directly) -----------

def test_default_parser_extracts_title_date_source_body():
    parser = DefaultParser()
    article = parser.parse("https://www.reuters.com/business/tesla-earnings/", SAMPLE_HTML)
    assert article["title"] == "Tesla Reports Record Quarterly Earnings"
    assert article["publication_date"] == "2026-07-09T14:30:00Z"
    assert article["source"] == "reuters.com"
    assert "record quarterly earnings" in article["body_text"]
    assert "Copyright footer" not in article["body_text"]
    assert "tracking pixel" not in article["body_text"]


def test_default_parser_fallback_without_article_tag():
    parser = DefaultParser()
    article = parser.parse("https://www.cnbc.com/page/", NO_META_HTML)
    assert article["title"] == "Simple Page Title"
    assert "Just a paragraph" in article["body_text"]
    assert article["publication_date"] is None


def test_extract_links_returns_absolute_urls_only():
    parser = DefaultParser()
    links = parser.extract_links("https://www.reuters.com/business/tesla-earnings/", SAMPLE_HTML)
    assert "https://www.reuters.com/nav-link" in links
    assert "https://www.reuters.com/markets/" in links
    assert "https://www.cnbc.com/some-article/" in links
    assert not any(l.startswith("javascript:") for l in links)
    assert not any(l.startswith("mailto:") for l in links)


# -- registry / plug-and-play behaviour ---------------------------------------

def test_registry_picks_reuters_parser_for_reuters_domain():
    parser = get_parser("https://www.reuters.com/business/tesla-earnings/")
    assert isinstance(parser, ReutersParser)


def test_registry_picks_cnbc_parser_for_cnbc_domain():
    parser = get_parser("https://www.cnbc.com/2026/07/09/some-article.html")
    assert isinstance(parser, CNBCParser)


def test_registry_picks_yahoo_parser_for_yahoo_finance_subdomain():
    parser = get_parser("https://finance.yahoo.com/news/some-article.html")
    assert isinstance(parser, YahooParser)


def test_registry_falls_back_to_default_for_unknown_domain():
    parser = get_parser("https://www.some-unregistered-news-site.com/a")
    assert isinstance(parser, DefaultParser)
    assert not isinstance(parser, (ReutersParser, CNBCParser, YahooParser))


# -- site-specific override behaviour -----------------------------------------

def test_reuters_parser_prefers_articlebody_container():
    parser = ReutersParser()
    article = parser.parse("https://www.reuters.com/markets/fed-rates/", REUTERS_SPECIFIC_HTML)
    assert "held interest rates steady" in article["body_text"]
    assert article["title"] == "Fed Holds Rates Steady"


def test_reuters_parser_falls_back_when_no_special_container():
    """If the ArticleBody container isn't present, ReutersParser should
    still work via the inherited DefaultParser heuristic."""
    parser = ReutersParser()
    article = parser.parse("https://www.reuters.com/business/tesla-earnings/", SAMPLE_HTML)
    assert "record quarterly earnings" in article["body_text"]


def test_marketwatch_parser_strips_title_suffix():
    html = '<html><head><title>Stocks rally on Fed news - MarketWatch</title></head><body></body></html>'
    parser = MarketWatchParser()
    article = parser.parse("https://www.marketwatch.com/story/x", html)
    assert article["title"] == "Stocks rally on Fed news"
