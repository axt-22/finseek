"""
Reuters-specific overrides.

Reuters' article pages wrap body content in a `div[data-testid="ArticleBody"]`
container rather than a plain <article> tag. We prefer that container when
present and fall back to the generic heuristic otherwise, so this class
keeps working even if Reuters' markup partially changes.
"""
from bs4 import BeautifulSoup

from crawler.parsers.default_parser import DefaultParser


class ReutersParser(DefaultParser):
    def extract_body(self, soup: BeautifulSoup, url: str) -> str:
        container = soup.find("div", attrs={"data-testid": "ArticleBody"})
        if container:
            paragraphs = container.find_all("p")
            text_parts = [p.get_text(" ", strip=True) for p in paragraphs]
            text_parts = [t for t in text_parts if t]
            if text_parts:
                return "\n".join(text_parts).strip()

        # Fall back to the generic <article>/<p> heuristic.
        return super().extract_body(soup, url)
