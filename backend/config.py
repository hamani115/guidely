import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


EMBEDDING_MODEL_NAME = os.getenv(
    "EMBEDDING_MODEL_NAME",
    "sentence-transformers/all-MiniLM-L6-v2",
)

LLM_MODEL_NAME = os.getenv(
    "LLM_MODEL_NAME",
    "qwen2.5:3b-instruct",
)

LLM_TIMEOUT_SECONDS = float(
    os.getenv("LLM_TIMEOUT_SECONDS", "120")
)

CHUNK_MAX_TOKENS = int(
    os.getenv(
        "CHUNK_MAX_TOKENS",
        "180",
    )
)

CHUNK_OVERLAP_TOKENS = int(
    os.getenv(
        "CHUNK_OVERLAP_TOKENS",
        "30",
    )
)

CONTEXT_TOKENS = int(
    os.getenv(
        "CONTEXT_TOKENS",
        "40",
    )
)


MIN_RELEVANCE_SCORE = float(
    os.getenv(
        "MIN_RELEVANCE_SCORE",
        "0.35",
    )
)

MIN_ANSWER_REFERENCE_COVERAGE = float(
    os.getenv(
        "MIN_ANSWER_REFERENCE_COVERAGE",
        "0.90",
    )
)


# Logic version used to invalidate cached embeddings when indexing/chunking behavior changes.
CACHE_VERSION = int(
    os.getenv(
        "CACHE_VERSION",
        "3",
    )
)
