"""
Logging configuration: where logs go and how verbose they are.
"""
import os

from .base import BASE_DIR

LOG_DIR = os.path.join(BASE_DIR, "logs")
LOG_FILE = os.path.join(LOG_DIR, "crawler.log")
LOG_LEVEL = "INFO"

os.makedirs(LOG_DIR, exist_ok=True)
