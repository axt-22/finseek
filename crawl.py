#!/usr/bin/env python3
"""
Entry point for Phase 1 deliverable.

Usage:
    python crawl.py
    python crawl.py --max-pages 50 --threads 8
    python crawl.py --seed-urls https://www.reuters.com/business/finance/ --allowed-domains reuters.com
"""
import argparse
import sys

import config
from crawler.crawler import CrawlerManager
from logger_config import get_logger
from storage import get_storage

logger = get_logger(__name__)


def parse_args():
    p = argparse.ArgumentParser(description="Financial news crawler (Phase 1)")
    p.add_argument("--max-pages", type=int, default=config.MAX_PAGES)
    p.add_argument("--threads", type=int, default=config.NUM_THREADS)
    p.add_argument("--seed-urls", nargs="*", default=config.SEED_URLS)
    p.add_argument("--allowed-domains", nargs="*", default=config.ALLOWED_DOMAINS)
    p.add_argument("--rate-limit", type=float, default=config.RATE_LIMIT_SECONDS)
    p.add_argument("--db-path", type=str, default=config.DATABASE_PATH)
    return p.parse_args()


def main():
    args = parse_args()

    storage = get_storage(db_path=args.db_path)

    manager = CrawlerManager(
        seed_urls=args.seed_urls,
        allowed_domains=args.allowed_domains,
        storage=storage,
        max_pages=args.max_pages,
        num_threads=args.threads,
        request_timeout=config.REQUEST_TIMEOUT,
        rate_limit_seconds=args.rate_limit,
        max_retries=config.MAX_RETRIES,
        user_agent=config.USER_AGENT,
        min_body_length=config.MIN_BODY_LENGTH,
    )

    stats = manager.run()

    print("\n--- Crawl summary ---")
    for k, v in stats.items():
        print(f"{k:>16}: {v}")
    print(f"{'total in db':>16}: {storage.article_count()}")
    storage.close()


if __name__ == "__main__":
    sys.exit(main())
