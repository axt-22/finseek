"""
DefaultParser: generic heuristic extraction that works reasonably well on
most news sites, using common conventions (og:title, article:published_time,
<article> tag, etc).

Used directly for any domain without a dedicated subclass, and as the base
class every site-specific parser inherits from - so a site-specific parser
only needs to override the one or two hooks where that site actually
diverges from the convention.
"""
from bs4 import BeautifulSoup

from crawler.parsers.base_parser import BaseParser

DATE_META_NAMES = [
    ("property", "article:published_time"),
    ("property", "og:published_time"),
    ("name", "pubdate"),
    ("name", "publishdate"),
    ("name", "publish-date"),
    ("name", "date"),
    ("itemprop", "datePublished"),
]


class DefaultParser(BaseParser):
    def extract_title(self, soup: BeautifulSoup, url: str) -> str | None:
        og_title = soup.find("meta", attrs={"property": "og:title"})
        if og_title and og_title.get("content"):
            return og_title["content"].strip()

        if soup.title and soup.title.string:
            return soup.title.string.strip()

        h1 = soup.find("h1")
        if h1 and h1.get_text(strip=True):
            return h1.get_text(strip=True)

        return None

    def extract_publication_date(self, soup: BeautifulSoup, url: str) -> str | None:
        for attr, value in DATE_META_NAMES:
            tag = soup.find("meta", attrs={attr: value})
            if tag and tag.get("content"):
                return tag["content"].strip()

        time_tag = soup.find("time")
        if time_tag:
            if time_tag.get("datetime"):
                return time_tag["datetime"].strip()
            text = time_tag.get_text(strip=True)
            if text:
                return text

        return None

    def extract_body(self, soup: BeautifulSoup, url: str) -> str:
        article_tag = soup.find("article")
        if article_tag:
            paragraphs = article_tag.find_all("p")
        else:
            paragraphs = soup.find_all("p")

        text_parts = [p.get_text(" ", strip=True) for p in paragraphs]
        text_parts = [t for t in text_parts if t]
        return "\n".join(text_parts).strip()

    def extract_source(self, url: str) -> str:
        return self._domain_of(url)
