import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from indexing.bm25 import idf, term_score


def test_idf_decreases_as_document_frequency_increases():
    common = idf(total_documents=1000, document_frequency=900)
    rare = idf(total_documents=1000, document_frequency=5)
    assert rare > common


def test_idf_is_non_negative_for_very_common_terms():
    # A term in every document shouldn't get a negative IDF (the "+1"
    # inside the log keeps this from going negative, unlike the
    # classic Robertson-Sparck Jones formula).
    value = idf(total_documents=100, document_frequency=100)
    assert value >= 0


def test_idf_zero_documents_is_safe():
    assert idf(total_documents=0, document_frequency=0) == 0.0


def test_term_score_increases_with_term_frequency():
    low_tf = term_score(
        term_frequency=1, document_frequency=10, doc_length=100,
        total_documents=1000, avg_doc_length=100,
    )
    high_tf = term_score(
        term_frequency=10, document_frequency=10, doc_length=100,
        total_documents=1000, avg_doc_length=100,
    )
    assert high_tf > low_tf


def test_term_score_saturates_for_very_high_term_frequency():
    # BM25's whole point vs. raw TF: doubling an already-high term
    # frequency shouldn't roughly double the score.
    score_10 = term_score(
        term_frequency=10, document_frequency=10, doc_length=100,
        total_documents=1000, avg_doc_length=100,
    )
    score_100 = term_score(
        term_frequency=100, document_frequency=10, doc_length=100,
        total_documents=1000, avg_doc_length=100,
    )
    assert score_100 > score_10
    assert score_100 < score_10 * 2


def test_term_score_penalizes_longer_documents():
    short_doc = term_score(
        term_frequency=5, document_frequency=10, doc_length=50,
        total_documents=1000, avg_doc_length=100,
    )
    long_doc = term_score(
        term_frequency=5, document_frequency=10, doc_length=500,
        total_documents=1000, avg_doc_length=100,
    )
    assert short_doc > long_doc


def test_term_score_zero_avg_length_is_safe():
    assert term_score(
        term_frequency=1, document_frequency=1, doc_length=0,
        total_documents=1, avg_doc_length=0,
    ) == 0.0
