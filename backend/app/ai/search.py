"""Natural-language log search: translate a plain-English query into structured
filters with Claude, which the log service then executes as SQL.

E.g. "show 500 errors from the payment service yesterday" ->
{level: ERROR, source: "payment", contains: "500", start: ..., end: ...}.

(Semantic pgvector ranking is a planned enhancement; this covers the NL->filter
translation, which works on any backend and needs no embeddings.)
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.ai.client import get_anthropic
from app.core.config import settings
from app.model.log import LogLevel


class LogSearchFilters(BaseModel):
    """Structured filters Claude extracts from a natural-language query."""

    level: Optional[LogLevel] = Field(default=None, description="Severity if the query implies one")
    source: Optional[str] = Field(default=None, description="Service/source name if named")
    request_id: Optional[str] = Field(default=None, description="Correlation id if given")
    contains: Optional[str] = Field(default=None, description="Key phrase to substring-match in the message")
    start: Optional[datetime] = Field(default=None, description="Inclusive lower bound on event time (ISO 8601)")
    end: Optional[datetime] = Field(default=None, description="Exclusive upper bound on event time (ISO 8601)")


def _system_prompt(now: datetime) -> str:
    return (
        "You translate a natural-language log search into structured filters. "
        f"The current time is {now.isoformat()}. Resolve relative times "
        "('yesterday', 'last hour') into absolute ISO-8601 bounds. Only set a "
        "field when the query clearly implies it; leave the rest null. Map words "
        "like 'errors'/'500s'/'failures' to level=ERROR when appropriate, and put "
        "distinctive tokens (status codes, keywords) in `contains`."
    )


async def translate_query(query: str, now: Optional[datetime] = None) -> Optional[LogSearchFilters]:
    """Turn an NL query into :class:`LogSearchFilters`, or ``None`` if AI is off."""
    client = get_anthropic()
    if client is None:
        return None
    now = now or datetime.now().astimezone()
    response = await client.messages.parse(
        model=settings.ANTHROPIC_MODEL,
        max_tokens=1024,
        system=_system_prompt(now),
        messages=[{"role": "user", "content": query}],
        output_format=LogSearchFilters,
    )
    return response.parsed_output
