#!/usr/bin/env python3
"""
Builds/updates the inverted index from whatever articles are currently
in data/news.db.

By default this is now a catch-up pass (Phase 4): only articles missing
from document_stats get indexed; anything already indexed is untouched.
That matters most for `python crawl.py` runs, since the crawler already
indexes each article as it's stored -- this is now mainly for catching
up articles that predate that wiring, or that came from some other
import path.

Pass --rebuild for the old Phase 2 behavior: clear the whole index and
build it from scratch. Needed after changing tokenization/stemming
rules, since old postings would be stale under new preprocessing either
way -- an incremental catch-up can't fix that, only a full rebuild can.

Usage:
    python build_index.py               # catch-up (default)
    python build_index.py --rebuild     # full rebuild
    python build_index.py --db-path data/news.db
"""
import argparse
import sys

import config
from indexing.index_builder import IndexBuilder
from logger_config import get_logger
from storage import get_storage

logger = get_logger(__name__)


def parse_args():
    p = argparse.ArgumentParser(description="Build/update the search index")
    p.add_argument("--db-path", type=str, default=config.DATABASE_PATH)
    p.add_argument("--rebuild", action="store_true",
                    help="Clear the index and rebuild from scratch instead of an incremental catch-up.")
    return p.parse_args()


def main():
    args = parse_args()
    storage = get_storage(db_path=args.db_path)

    if storage.article_count() == 0:
        print("No articles found in the database. Run 'python crawl.py' first.")
        storage.close()
        return 1

    builder = IndexBuilder(storage)

    if args.rebuild:
        print(f"Rebuilding index from scratch for {storage.article_count()} articles...")
        stats = builder.build()
        print("\n--- Index rebuild summary ---")
    else:
        print(f"Checking {storage.article_count()} articles for anything not yet indexed...")
        stats = builder.build_incremental()
        print("\n--- Incremental index update summary ---")

    for k, v in stats.items():
        print(f"{k:>24}: {v}")
    storage.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
