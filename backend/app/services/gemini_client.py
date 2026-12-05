"""Shared Gemini client factory."""

from functools import lru_cache

from google import genai

from app.config import require_gemini_api_key


@lru_cache(maxsize=1)
def get_gemini_client():
    return genai.Client(api_key=require_gemini_api_key())

