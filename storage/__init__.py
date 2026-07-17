"""
storage package.

Exposes BaseStorage (the interface) and SQLiteStorage (today's
implementation), plus a get_storage() factory so callers don't need to
know which backend is in use. The Phase 2 index builder will depend on
BaseStorage the same way the crawler does.
"""
import config
from storage.base_storage import BaseStorage
from storage.sqlite_storage import SQLiteStorage


def get_storage(db_path: str = None) -> BaseStorage:
    """Factory for the configured storage backend. Only SQLite exists
    today; swapping backends later means adding a branch here, not
    touching crawler or index-builder code."""
    return SQLiteStorage(db_path=db_path or config.DATABASE_PATH)


__all__ = ["BaseStorage", "SQLiteStorage", "get_storage"]
