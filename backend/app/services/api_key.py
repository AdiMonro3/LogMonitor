"""API-key business logic: minting, authentication, listing and revocation.

Keys are stored only as hashes (see :mod:`app.utils.security`). The raw key is
returned exactly once, from :func:`create_api_key`.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.api_key import ApiKey
from app.model.base import utcnow
from app.schemas.api_key import ApiKeyCreate
from app.services.exceptions import AuthError, NotFoundError
from app.utils.security import generate_api_key, hash_api_key


async def create_api_key(
    db: AsyncSession, tenant_id: int, data: ApiKeyCreate
) -> tuple[ApiKey, str]:
    """Mint a key for a tenant.

    Returns ``(api_key_row, raw_key)``. The raw key is plaintext and must be
    surfaced to the caller immediately — it is never recoverable afterwards.
    """
    raw_key, prefix, key_hash = generate_api_key()
    api_key = ApiKey(
        tenant_id=tenant_id,
        name=data.name,
        prefix=prefix,
        key_hash=key_hash,
    )
    db.add(api_key)
    await db.commit()
    await db.refresh(api_key)
    return api_key, raw_key


async def authenticate_api_key(db: AsyncSession, raw_key: str) -> ApiKey:
    """Resolve a raw key to its ``ApiKey`` row, or raise ``AuthError``.

    Rejects unknown and revoked keys. On success, stamps ``last_used_at`` so we
    can spot stale keys. Callers derive the tenant from ``api_key.tenant_id``.
    """
    key_hash = hash_api_key(raw_key)
    result = await db.execute(select(ApiKey).where(ApiKey.key_hash == key_hash))
    api_key = result.scalar_one_or_none()
    if api_key is None or api_key.revoked:
        raise AuthError("invalid or revoked API key")

    api_key.last_used_at = utcnow()
    await db.commit()
    await db.refresh(api_key)
    return api_key


async def list_api_keys(db: AsyncSession, tenant_id: int) -> list[ApiKey]:
    """List a tenant's keys, newest first. (Serialise via ``ApiKeyRead`` so the
    hash never leaves the service.)"""
    result = await db.execute(
        select(ApiKey)
        .where(ApiKey.tenant_id == tenant_id)
        .order_by(ApiKey.created_at.desc())
    )
    return list(result.scalars().all())


async def revoke_api_key(db: AsyncSession, tenant_id: int, key_id: int) -> ApiKey:
    """Soft-revoke a tenant's key. Raises ``NotFoundError`` if the key doesn't
    exist or belongs to another tenant. Idempotent — re-revoking is a no-op."""
    result = await db.execute(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.tenant_id == tenant_id)
    )
    api_key = result.scalar_one_or_none()
    if api_key is None:
        raise NotFoundError(f"api key {key_id} not found")

    api_key.revoked = True
    await db.commit()
    await db.refresh(api_key)
    return api_key
