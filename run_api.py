#!/usr/bin/env python3
"""
Entry point for the Phase 3 backend deliverable.

Usage:
    python run_api.py
    python run_api.py --port 8080 --reload
"""
import argparse

import uvicorn

import config


def parse_args():
    p = argparse.ArgumentParser(description="Financial news search API (Phase 3)")
    p.add_argument("--host", type=str, default=config.API_HOST)
    p.add_argument("--port", type=int, default=config.API_PORT)
    p.add_argument("--reload", action="store_true", help="Auto-reload on code changes (dev only)")
    return p.parse_args()


def main():
    args = parse_args()
    uvicorn.run("api.main:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
