"""
Turns a raw query string into ranked search results: preprocess the
query the same way documents were preprocessed at index time, look up
each term's posting list, accumulate BM25 scores per document, and
return the top-k articles with their metadata and a snippet.
"""
import config
from indexing import bm25
from indexing.preprocessor import preprocess
from storage.base_storage import BaseStorage


def _make_snippet(body_text: str, length: int = config.SNIPPET_LENGTH) -> str:
    if not body_text:
        return ""
    text = " ".join(body_text.split())  # collapse whitespace/newlines
    if len(text) <= length:
        return text
    truncated = text[:length].rsplit(" ", 1)[0]
    return truncated + "..."


class QueryProcessor:
    def __init__(self, storage: BaseStorage):
        self.storage = storage

    def search(self, query_text: str, top_k: int = config.DEFAULT_TOP_K) -> list[dict]:
        query_terms = preprocess(query_text)
        if not query_terms:
            return []

        total_documents, avg_doc_length = self.storage.get_corpus_stats()
        if total_documents == 0:
            return []

        scores: dict[int, float] = {}
        for term in set(query_terms):
            term_id = self.storage.get_term_id(term)
            if term_id is None:
                continue
            postings = self.storage.get_postings_for_term(term_id)
            document_frequency = len(postings)
            for row in postings:
                article_id = row["article_id"]
                doc_length = self.storage.get_document_length(article_id)
                if doc_length is None:
                    continue
                contribution = bm25.term_score(
                    term_frequency=row["term_frequency"],
                    document_frequency=document_frequency,
                    doc_length=doc_length,
                    total_documents=total_documents,
                    avg_doc_length=avg_doc_length,
                )
                scores[article_id] = scores.get(article_id, 0.0) + contribution

        if not scores:
            return []

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
        articles_by_id = {row["id"]: row for row in self.storage.get_articles_by_ids(
            [article_id for article_id, _ in ranked]
        )}

        results = []
        for article_id, score in ranked:
            article = articles_by_id.get(article_id)
            if article is None:
                continue
            results.append({
                "article_id": article_id,
                "score": round(score, 4),
                "title": article["title"],
                "source": article["source"],
                "publication_date": article["publication_date"],
                "url": article["url"],
                "snippet": _make_snippet(article["body_text"]),
            })
        return results
