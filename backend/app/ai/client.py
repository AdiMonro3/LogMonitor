"""Lazy Anthropic async client.

The AI features (anomaly detection, NL search) are optional: when
``ANTHROPIC_API_KEY`` is unset, ``get_anthropic()`` returns ``None`` and callers
skip the AI path rather than failing. Model id comes from settings
(defaults to claude-sonnet-4-6, per the project build plan).
"""

from typing import Optional

from anthropic import AsyncAnthropic

from app.core.config import settings

_client: Optional[AsyncAnthropic] = None


def get_anthropic() -> Optional[AsyncAnthropic]:
    """Return a shared async Anthropic client, or ``None`` if no key is set."""
    global _client
    if not settings.ANTHROPIC_API_KEY:
        return None
    if _client is None:
        _client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
    return _client
