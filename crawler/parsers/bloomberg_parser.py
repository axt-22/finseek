"""
Bloomberg-specific parser.

Bloomberg's article markup fits the generic heuristic well enough that no
overrides are needed yet - this class exists mainly to keep the registry
explicit about every configured domain having a named parser, and as an
obvious place to add overrides if Bloomberg's markup needs special
handling later (e.g. for paywalled/truncated content).
"""
from crawler.parsers.default_parser import DefaultParser


class BloombergParser(DefaultParser):
    pass
