import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from indexing.preprocessor import (
    filter_short,
    preprocess,
    remove_stopwords,
    tokenize,
)


def test_tokenize_lowercases_and_splits():
    tokens = tokenize("Tesla Reports Record Q3 Earnings!")
    assert tokens == ["tesla", "reports", "record", "q", "earnings"]


def test_tokenize_keeps_apostrophe_words_together():
    tokens = tokenize("The Fed's rate decision wasn't expected.")
    assert "fed's" in tokens
    assert "wasn't" in tokens


def test_tokenize_drops_pure_numbers_and_punctuation():
    tokens = tokenize("Shares rose 3.5% to $120.50 on Monday.")
    assert "3" not in tokens
    assert all(t.isalpha() or "'" in t for t in tokens)


def test_remove_stopwords():
    tokens = ["the", "market", "is", "up", "today"]
    result = remove_stopwords(tokens)
    assert "the" not in result
    assert "is" not in result
    assert "market" in result
    assert "today" in result


def test_filter_short_drops_below_min_length():
    tokens = ["a", "an", "ai", "tesla"]
    result = filter_short(tokens, min_length=3)
    assert result == ["tesla"]


def test_preprocess_full_pipeline_stems_and_removes_stopwords():
    terms = preprocess("Tesla reported record earnings for the quarter.")
    assert "the" not in terms
    assert "for" not in terms
    # "reported" -> "report", "earnings" -> "earn" (stemmed)
    assert "report" in terms
    assert "earn" in terms


def test_preprocess_empty_string():
    assert preprocess("") == []
