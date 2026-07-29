"""Natural-language log search endpoint.

Two-step, and degrades gracefully by what's configured:
  1. If Claude is configured, translate the query to structured filters.
  2. If Voyage is configured, embed the query and rank by semantic similarity
     (pgvector), narrowed by those filters. Otherwise fall back to a plain
     filtered query. If neither is configured, 503.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import embed_query
from app.ai.search import translate_query
from app.routes.deps import get_current_tenant_id, get_db
from app.schemas.log import LogRead
from app.services import log as log_svc

router = APIRouter(prefix="/search", tags=["search"])


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, description="Natural-language query, e.g. '500 errors from auth yesterday'")
    limit: int = Field(default=100, ge=1, le=1000)


class SearchResponse(BaseModel):
    mode: str  # "semantic" | "filters"
    filters: dict
    results: list[LogRead]


@router.post("", response_model=SearchResponse)
async def search_logs(
    body: SearchRequest,
    tenant_id: int = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> SearchResponse:
    """Answer a natural-language log query for the current tenant."""
    filters = await translate_query(body.query)  # None if Claude not configured
    f = filters.model_dump() if filters else {}

    query_vector = await embed_query(body.query)  # None if Voyage not configured

    # Vector search relies on pgvector operators (<=>); it only works on Postgres.
    # On SQLite (the zero-dependency local default) embeddings are never stored, so
    # fall back to the filter path rather than emitting SQL SQLite can't parse.
    is_postgres = db.bind is not None and db.bind.dialect.name == "postgresql"

    if query_vector is not None and is_postgres:
        logs = await log_svc.semantic_search(
            db, tenant_id, query_vector,
            level=f.get("level"), source=f.get("source"), request_id=f.get("request_id"),
            contains=f.get("contains"), start=f.get("start"), end=f.get("end"),
            limit=body.limit,
        )
        mode = "semantic"
    elif filters is not None:
        logs = await log_svc.list_logs(
            db, tenant_id,
            level=f.get("level"), source=f.get("source"), request_id=f.get("request_id"),
            contains=f.get("contains"), start=f.get("start"), end=f.get("end"),
            limit=body.limit,
        )
        mode = "filters"
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Search is unavailable (configure VOYAGE_AI_API and/or ANTHROPIC_API_KEY)",
        )

    filters_out = filters.model_dump(mode="json", exclude_none=True) if filters else {}
    return SearchResponse(
        mode=mode,
        filters=filters_out,
        results=[LogRead.model_validate(log) for log in logs],
    )
