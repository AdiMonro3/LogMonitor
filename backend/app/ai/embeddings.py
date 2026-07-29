"""Voyage AI embeddings for semantic log search.

Optional: when ``VOYAGE_AI_API`` is unset, ``embed_*`` return ``None`` and
callers skip the semantic path. Documents (log messages) and queries are
embedded with the matching Voyage ``input_type`` for best retrieval quality.

Uses Voyage's *sync* client (requests + certifi) offloaded to a thread, rather
than its aiohttp async client — the latter uses the OS trust store, which isn't
reliably wired up for Python on macOS. requests+certifi verifies TLS everywhere.
"""

import asyncio
from typing import Optional

import voyageai

from app.core.config import settings

_client: Optional[voyageai.Client] = None


def _get_client() -> Optional[voyageai.Client]:
    global _client
    if not settings.VOYAGE_AI_API:
        return None
    if _client is None:
        _client = voyageai.Client(api_key=settings.VOYAGE_AI_API)
    return _client


def embeddings_enabled() -> bool:
    return bool(settings.VOYAGE_AI_API)


async def embed_documents(texts: list[str]) -> Optional[list[list[float]]]:
    """Embed log messages for storage. Returns ``None`` if Voyage isn't configured."""
    client = _get_client()
    if client is None or not texts:
        return None
    result = await asyncio.to_thread(
        client.embed, texts, model=settings.VOYAGE_MODEL, input_type="document"
    )
    return result.embeddings


async def embed_query(text: str) -> Optional[list[float]]:
    """Embed a search query. Returns ``None`` if Voyage isn't configured."""
    client = _get_client()
    if client is None:
        return None
    result = await asyncio.to_thread(
        client.embed, [text], model=settings.VOYAGE_MODEL, input_type="query"
    )
    return result.embeddings[0]
