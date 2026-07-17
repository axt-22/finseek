"""
Storage paths. Schema now lives under storage/ rather than db/, since
storage is its own pipeline module (Crawler -> Fetcher -> Parser ->
Storage) that future phases (index builder, search API) will also read
from directly.
"""
import os

from .base import BASE_DIR

DATA_DIR = os.path.join(BASE_DIR, "data")
DATABASE_PATH = os.path.join(DATA_DIR, "news.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "storage", "schema.sql")

os.makedirs(DATA_DIR, exist_ok=True)
