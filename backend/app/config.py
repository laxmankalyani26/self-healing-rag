"""Application configuration and persistent paths."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("RAG_DATA_DIR", BACKEND_ROOT / "data")).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
VECTORSTORE_DIR = Path(os.getenv("RAG_VECTORSTORE_DIR", BACKEND_ROOT / "vectorstore")).resolve()
REGISTRY_PATH = DATA_DIR / "documents.json"

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))
TOP_K = int(os.getenv("TOP_K", "5"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "2"))
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "1.0"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "120"))


class ProviderConfigurationError(RuntimeError):
    """Raised when a required model provider credential is missing."""


def require_gemini_api_key() -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise ProviderConfigurationError(
            "GEMINI_API_KEY is not configured. Set it in your environment or deployment secrets."
        )
    return key

