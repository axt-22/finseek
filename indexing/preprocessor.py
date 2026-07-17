"""
Text preprocessing pipeline shared by the index builder and the query
processor, so a document body and a search query are normalized
identically before terms are compared.

Pipeline: lowercase -> tokenize -> drop stopwords/short tokens -> stem.
"""
import re

import config
from indexing.stemmer import stem as porter_stem
from indexing.stopwords import STOPWORDS

# Words, optionally with a single internal apostrophe (so "don't",
# "fed's" stay one token instead of splitting into fragments).
_TOKEN_RE = re.compile(r"[a-z]+(?:'[a-z]+)?")


def tokenize(text: str) -> list[str]:
    """Lowercase and split into word tokens. Punctuation, digits, and
    symbols act as separators (a plain number like "500" is dropped --
    it can't be usefully stemmed/matched as a term; numeric filtering
    of a different kind could be added later without touching this
    pipeline's shape)."""
    return _TOKEN_RE.findall(text.lower())


def remove_stopwords(tokens: list[str]) -> list[str]:
    return [t for t in tokens if t not in STOPWORDS]


def filter_short(tokens: list[str], min_length: int = config.MIN_TOKEN_LENGTH) -> list[str]:
    return [t for t in tokens if len(t) >= min_length]


def stem_tokens(tokens: list[str]) -> list[str]:
    if not config.USE_STEMMING:
        return tokens
    return [porter_stem(t) for t in tokens]


def preprocess(text: str) -> list[str]:
    """Full pipeline: raw text -> list of index-ready terms."""
    tokens = tokenize(text)
    tokens = remove_stopwords(tokens)
    tokens = filter_short(tokens)
    tokens = stem_tokens(tokens)
    return tokens
