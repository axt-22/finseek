"""
Search-engine-core configuration (Phase 2): text preprocessing, BM25
ranking, and index-build settings.
"""

# -- Text preprocessing -------------------------------------------------------
MIN_TOKEN_LENGTH = 2          # drop tokens shorter than this after cleaning
USE_STEMMING = True            # apply Porter stemming to tokens

# -- BM25 ranking ----------------------------------------------------------------
BM25_K1 = 1.5   # term-frequency saturation: higher = TF matters longer before saturating
BM25_B = 0.75   # length normalization: 0 = none, 1 = fully normalize by doc length

# -- Query processor -----------------------------------------------------------------
DEFAULT_TOP_K = 10            # results returned per query
SNIPPET_LENGTH = 220           # characters shown per result

# -- Index builder ---------------------------------------------------------------------
INDEX_BUILD_BATCH_SIZE = 200  # articles processed per DB commit batch
