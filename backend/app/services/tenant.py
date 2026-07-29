"""Tenant business logic.

A tenant is the top-level isolation boundary; every other record hangs off one.
These functions own their own transactions (commit + refresh) and raise
domain errors from :mod:`app.services.exceptions` rather than HTTP errors.
"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.tenant import Tenant
from app.schemas.tenant import TenantCreate
from app.services.exceptions import ConflictError, NotFoundError


async def create_tenant(db: AsyncSession, data: TenantCreate) -> Tenant:
    """Create a tenant. Raises ``ConflictError`` if the slug is already taken."""
    tenant = Tenant(name=data.name, slug=data.slug, plan=data.plan)
    db.add(tenant)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(f"slug '{data.slug}' is already in use") from exc
    await db.refresh(tenant)
    return tenant


async def get_tenant(db: AsyncSession, tenant_id: int) -> Tenant:
    """Fetch a tenant by id. Raises ``NotFoundError`` if it doesn't exist."""
    tenant = await db.get(Tenant, tenant_id)
    if tenant is None:
        raise NotFoundError(f"tenant {tenant_id} not found")
    return tenant


async def get_tenant_by_slug(db: AsyncSession, slug: str) -> Tenant | None:
    """Fetch a tenant by its unique slug, or ``None`` if there's no match."""
    result = await db.execute(select(Tenant).where(Tenant.slug == slug))
    return result.scalar_one_or_none()


async def list_tenants(
    db: AsyncSession, *, limit: int = 100, offset: int = 0
) -> list[Tenant]:
    """List tenants, newest first."""
    result = await db.execute(
        select(Tenant).order_by(Tenant.created_at.desc()).limit(limit).offset(offset)
    )
    return list(result.scalars().all())
