"""
Yahoo Finance-specific overrides.

Yahoo wraps article body content in `div.caas-body`. Prefer that
container; fall back to the generic heuristic otherwise.
"""
from bs4 import BeautifulSoup

from crawler.parsers.default_parser import DefaultParser


class YahooParser(DefaultParser):
    def extract_body(self, soup: BeautifulSoup, url: str) -> str:
        container = soup.find("div", class_="caas-body")
        if container:
            paragraphs = container.find_all("p")
            text_parts = [p.get_text(" ", strip=True) for p in paragraphs]
            text_parts = [t for t in text_parts if t]
            if text_parts:
                return "\n".join(text_parts).strip()

        return super().extract_body(soup, url)
