"""
Shared base path used by every other config module. Kept separate so
crawler.py, database.py, logging.py, and (later) search.py can each depend
on it without depending on each other.
"""
import os

# Project root (one level up from the config/ package itself).
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
