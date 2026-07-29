"""API-key management for the authenticated tenant.

All endpoints are scoped to the tenant resolved from the caller's own API key,
so a tenant can only ever create/list/revoke its own keys.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.routes.deps import get_current_tenant_id, get_db
from app.schemas.api_key import ApiKeyCreate, ApiKeyCreatedResponse, ApiKeyRead
from app.services import api_key as key_svc

router = APIRouter(prefix="/api-keys", tags=["api-keys"])


@router.post("", response_model=ApiKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    data: ApiKeyCreate,
    tenant_id: int = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> ApiKeyCreatedResponse:
    """Mint a new key for the current tenant. The raw key is returned only here."""
    api_key, raw_key = await key_svc.create_api_key(db, tenant_id, data)
    return ApiKeyCreatedResponse(
        id=api_key.id,
        name=api_key.name,
        prefix=api_key.prefix,
        revoked=api_key.revoked,
        last_used_at=api_key.last_used_at,
        created_at=api_key.created_at,
        key=raw_key,
    )


@router.get("", response_model=list[ApiKeyRead])
async def list_api_keys(
    tenant_id: int = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> list[ApiKeyRead]:
    """List the current tenant's keys (never exposes the hash or raw key)."""
    keys = await key_svc.list_api_keys(db, tenant_id)
    return [ApiKeyRead.model_validate(k) for k in keys]


@router.delete("/{key_id}", response_model=ApiKeyRead)
async def revoke_api_key(
    key_id: int,
    tenant_id: int = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> ApiKeyRead:
    """Revoke one of the current tenant's keys. (Not owned/found -> 404.)"""
    api_key = await key_svc.revoke_api_key(db, tenant_id, key_id)
    return ApiKeyRead.model_validate(api_key)
