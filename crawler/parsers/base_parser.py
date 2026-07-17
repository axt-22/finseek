"""
BaseParser: the interface every site-specific parser implements.

New sources become plug-and-play: subclass this, override whichever
extraction hooks the site actually needs something special for, and
register it in registry.PARSER_REGISTRY. No crawler or storage code
changes required.

Each hook has a sensible generic default (see DefaultParser), so a new
subclass only needs to override what's actually different about that
site's markup - e.g. just extract_body if the site wraps content in a
distinctive <div> instead of a plain <article> tag.
"""
from abc import ABC, abstractmethod
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

NOISE_TAGS = ["script", "style", "nav", "footer", "aside", "form", "noscript"]


class BaseParser(ABC):
    """Interface for turning one page's HTML into a structured article."""

    @abstractmethod
    def extract_title(self, soup: BeautifulSoup, url: str) -> str | None:
        raise NotImplementedError

    @abstractmethod
    def extract_publication_date(self, soup: BeautifulSoup, url: str) -> str | None:
        raise NotImplementedError

    @abstractmethod
    def extract_body(self, soup: BeautifulSoup, url: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def extract_source(self, url: str) -> str:
        raise NotImplementedError

    def parse(self, url: str, html: str) -> dict:
        """Run all extraction hooks and assemble the structured article.
        Subclasses generally shouldn't need to override this - override
        the individual extract_* hooks instead."""
        soup = BeautifulSoup(html, "lxml")
        self._strip_noise(soup)
        return {
            "url": url,
            "title": self.extract_title(soup, url),
            "publication_date": self.extract_publication_date(soup, url),
            "source": self.extract_source(url),
            "body_text": self.extract_body(soup, url),
        }

    def extract_links(self, url: str, html: str) -> list[str]:
        """Outbound links on the page. Shared across all parsers; override
        only if a site needs bespoke link discovery (e.g. links injected
        via a JSON blob instead of <a> tags)."""
        soup = BeautifulSoup(html, "lxml")
        links = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith("javascript:") or href.startswith("mailto:"):
                continue
            absolute = urljoin(url, href)
            absolute = absolute.split("#")[0]
            if absolute.startswith("http://") or absolute.startswith("https://"):
                links.append(absolute)
        return links

    @staticmethod
    def _strip_noise(soup: BeautifulSoup):
        """Remove script/style/nav/footer/etc in place before extraction,
        so every extract_* hook works against cleaned markup."""
        for tag_name in NOISE_TAGS:
            for tag in soup.find_all(tag_name):
                tag.decompose()

    @staticmethod
    def _domain_of(url: str) -> str:
        netloc = urlparse(url).netloc.lower()
        netloc = netloc.split(":")[0]
        if netloc.startswith("www."):
            netloc = netloc[4:]
        return netloc
