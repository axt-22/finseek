"""
BM25 (Okapi) ranking.

score(D, Q) = sum over query terms t of:
    idf(t) * ( f(t,D) * (k1+1) ) / ( f(t,D) + k1 * (1 - b + b * |D|/avgdl) )

idf(t) = ln( (N - df(t) + 0.5) / (df(t) + 0.5) + 1 )

The "+1" inside the log (the modern/Lucene-style IDF, vs. the original
Robertson-Sparck Jones formula without it) keeps IDF non-negative even
for terms that appear in more than half the corpus, instead of letting
extremely common terms actively penalize a document's score.
"""
import math

import config


def idf(total_documents: int, document_frequency: int) -> float:
    if total_documents == 0:
        return 0.0
    return math.log((total_documents - document_frequency + 0.5) / (document_frequency + 0.5) + 1)


def term_score(
    term_frequency: int,
    document_frequency: int,
    doc_length: int,
    total_documents: int,
    avg_doc_length: float,
    k1: float = config.BM25_K1,
    b: float = config.BM25_B,
) -> float:
    """BM25 contribution of a single query term to a single document."""
    if avg_doc_length == 0:
        return 0.0
    numerator = term_frequency * (k1 + 1)
    denominator = term_frequency + k1 * (1 - b + b * (doc_length / avg_doc_length))
    return idf(total_documents, document_frequency) * (numerator / denominator)
