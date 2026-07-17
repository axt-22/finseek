"""
MarketWatch-specific overrides.

MarketWatch generally follows the standard <article>/<p> convention the
DefaultParser already handles, but its title sometimes carries a
" - MarketWatch" suffix in the <title> tag fallback that shouldn't end up
in stored article titles. This override strips that suffix; body/date
extraction is inherited unchanged.
"""
from bs4 import BeautifulSoup

from crawler.parsers.default_parser import DefaultParser

_TITLE_SUFFIX = " - MarketWatch"


class MarketWatchParser(DefaultParser):
    def extract_title(self, soup: BeautifulSoup, url: str) -> str | None:
        title = super().extract_title(soup, url)
        if title and title.endswith(_TITLE_SUFFIX):
            title = title[: -len(_TITLE_SUFFIX)].strip()
        return title
