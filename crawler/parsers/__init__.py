"""
parsers package.

Exposes the parser interface (BaseParser), the generic fallback
(DefaultParser), and the get_parser() factory that the crawler uses to
pick the right parser for a given URL.
"""
from crawler.parsers.base_parser import BaseParser
from crawler.parsers.default_parser import DefaultParser
from crawler.parsers.registry import PARSER_REGISTRY, get_parser

__all__ = ["BaseParser", "DefaultParser", "PARSER_REGISTRY", "get_parser"]
