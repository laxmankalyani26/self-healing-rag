"""Gemini-backed embeddings shared by ingestion and retrieval."""

from functools import lru_cache
from typing import List

from google.genai import types
from langchain_core.embeddings import Embeddings

from app.config import GEMINI_EMBEDDING_MODEL
from app.services.gemini_client import get_gemini_client


class GeminiEmbeddings(Embeddings):
    def __init__(self, client=None, model_name: str = GEMINI_EMBEDDING_MODEL):
        self.client = client or get_gemini_client()
        self.model_name = model_name

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        vectors: List[List[float]] = []
        for offset in range(0, len(texts), 64):
            batch = texts[offset : offset + 64]
            response = self.client.models.embed_content(
                model=self.model_name,
                contents=batch,
                config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
            )
            vectors.extend([embedding.values for embedding in response.embeddings])
        return vectors

    def embed_query(self, text: str) -> List[float]:
        response = self.client.models.embed_content(
            model=self.model_name,
            contents=text,
            config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
        )
        return response.embeddings[0].values


@lru_cache(maxsize=1)
def get_embeddings() -> GeminiEmbeddings:
    return GeminiEmbeddings()


__all__ = ["GeminiEmbeddings", "get_embeddings"]

