#!/usr/bin/env python3
"""
Entry point for Phase 2 deliverable.

Usage:
    python search.py
    python search.py --query "Tesla earnings"
    python search.py --top-k 5

Builds the index automatically on first run (or if the database has
articles but no index yet). Run build_index.py directly if you want to
rebuild after crawling new articles.
"""
import argparse
import sys

import config
from indexing.index_builder import IndexBuilder
from indexing.query_processor import QueryProcessor
from logger_config import get_logger
from storage import get_storage

logger = get_logger(__name__)


def parse_args():
    p = argparse.ArgumentParser(description="Financial news search (Phase 2)")
    p.add_argument("--query", type=str, default=None, help="Run one query and exit")
    p.add_argument("--top-k", type=int, default=config.DEFAULT_TOP_K)
    p.add_argument("--db-path", type=str, default=config.DATABASE_PATH)
    p.add_argument("--rebuild-index", action="store_true", help="Force a full index rebuild")
    return p.parse_args()


def print_results(query: str, results: list[dict]):
    print(f"\nQuery: {query}\n")
    if not results:
        print("No results found.\n")
        return
    for i, r in enumerate(results, start=1):
        print(f"{i}.")
        print(f"{r['source']}")
        print(f"Score: {r['score']}")
        if r.get("publication_date"):
            print(f"Date: {r['publication_date']}")
        print(f"URL: {r['url']}")
        print()
        print(r["snippet"])
        print()


def ensure_index(storage) -> bool:
    """Build the index if it doesn't exist yet. Returns False (and
    prints guidance) if there's nothing to index at all."""
    if storage.article_count() == 0:
        print("No articles found in the database. Run 'python crawl.py' first.")
        return False
    if not storage.index_is_built():
        print("No search index found -- building it now...")
        stats = IndexBuilder(storage).build()
        print(f"Indexed {stats['articles_indexed']} articles, "
              f"{stats['vocabulary_size']} unique terms "
              f"({stats['elapsed_seconds']}s).\n")
    return True


def main():
    args = parse_args()
    storage = get_storage(db_path=args.db_path)

    if args.rebuild_index:
        print("Rebuilding index...")
        stats = IndexBuilder(storage).build()
        print(f"Indexed {stats['articles_indexed']} articles, "
              f"{stats['vocabulary_size']} unique terms "
              f"({stats['elapsed_seconds']}s).\n")
    elif not ensure_index(storage):
        storage.close()
        return 1

    processor = QueryProcessor(storage)

    if args.query:
        results = processor.search(args.query, top_k=args.top_k)
        print_results(args.query, results)
        storage.close()
        return 0

    print("Financial News Search -- type a query, or 'quit' to exit.")
    try:
        while True:
            try:
                query = input("\nQuery: ").strip()
            except EOFError:
                break
            if not query:
                continue
            if query.lower() in ("quit", "exit"):
                break
            results = processor.search(query, top_k=args.top_k)
            if not results:
                print("No results found.\n")
                continue
            for i, r in enumerate(results, start=1):
                print(f"\n{i}.")
                print(f"{r['source']}")
                print(f"Score: {r['score']}")
                if r.get("publication_date"):
                    print(f"Date: {r['publication_date']}")
                print(f"URL: {r['url']}")
                print()
                print(r["snippet"])
    finally:
        storage.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
