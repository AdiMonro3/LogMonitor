"""Shared FastAPI dependencies for the HTTP layer.

The core is API-key authentication: `get_current_api_key` resolves the caller's
raw key to its `ApiKey` row (the single point that attaches tenant context to a
request), and `get_current_tenant_id` narrows that to just the tenant id for the
common case. Services then filter every query by that tenant_id.
"""

from typing import Optional

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.connectdb import get_db
from app.model.api_key import ApiKey
from app.services import api_key as key_svc
from app.services.exceptions import AuthError

__all__ = ["get_db", "get_current_api_key", "get_current_tenant_id"]


def _extract_raw_key(authorization: Optional[str], x_api_key: Optional[str]) -> str:
    """Pull the raw API key from either `X-API-Key` or `Authorization: Bearer`."""
    if x_api_key:
        return x_api_key.strip()
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[len("bearer ") :].strip()
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Missing API key (send 'X-API-Key' or 'Authorization: Bearer <key>')",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_api_key(
    db: AsyncSession = Depends(get_db),
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
) -> ApiKey:
    """Authenticate the request's API key and return its `ApiKey` row."""
    raw = _extract_raw_key(authorization, x_api_key)
    try:
        return await key_svc.authenticate_api_key(db, raw)
    except AuthError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked API key",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_tenant_id(
    api_key: ApiKey = Depends(get_current_api_key),
) -> int:
    """The tenant that owns the authenticating API key."""
    return api_key.tenant_id
