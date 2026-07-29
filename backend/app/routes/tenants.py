"""Tenant registration and self-lookup.

Registration is open (no auth) and is the one place a caller receives a raw API
key without already holding one — it bootstraps a tenant plus its first key.
"""

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.routes.deps import get_current_tenant_id, get_db
from app.schemas.api_key import ApiKeyCreate, ApiKeyCreatedResponse
from app.schemas.tenant import TenantCreate, TenantRead
from app.services import api_key as key_svc
from app.services import tenant as tenant_svc

router = APIRouter(prefix="/tenants", tags=["tenants"])


class TenantRegisterResponse(BaseModel):
    """Returned once at registration: the tenant plus its first API key. The raw
    key is only ever shown here — store it now, it can't be retrieved again."""

    tenant: TenantRead
    api_key: ApiKeyCreatedResponse


@router.post("", response_model=TenantRegisterResponse, status_code=status.HTTP_201_CREATED)
async def register_tenant(
    data: TenantCreate, db: AsyncSession = Depends(get_db)
) -> TenantRegisterResponse:
    """Create a tenant and its first API key. (Duplicate slug -> 409.)"""
    tenant = await tenant_svc.create_tenant(db, data)
    api_key, raw_key = await key_svc.create_api_key(
        db, tenant.id, ApiKeyCreate(name="default")
    )
    api_key_resp = ApiKeyCreatedResponse(
        id=api_key.id,
        name=api_key.name,
        prefix=api_key.prefix,
        revoked=api_key.revoked,
        last_used_at=api_key.last_used_at,
        created_at=api_key.created_at,
        key=raw_key,
    )
    return TenantRegisterResponse(
        tenant=TenantRead.model_validate(tenant), api_key=api_key_resp
    )


@router.get("/me", response_model=TenantRead)
async def get_my_tenant(
    tenant_id: int = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> TenantRead:
    """Return the tenant that owns the authenticating API key. (Missing -> 404.)"""
    tenant = await tenant_svc.get_tenant(db, tenant_id)
    return TenantRead.model_validate(tenant)
