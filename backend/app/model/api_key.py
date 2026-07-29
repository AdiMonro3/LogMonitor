from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.model.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.model.tenant import Tenant


class ApiKey(Base, TimestampMixin):
    """A credential a tenant uses to authenticate log ingestion requests.
    We never store the raw key — only its hash — so a DB leak can't be replayed."""

    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # Friendly label so a user can tell keys apart ("prod ingestion", "ci pipeline").
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    # First few chars of the key, shown in the UI for identification (e.g. "lm_a1b2…").
    prefix: Mapped[str] = mapped_column(String(16), index=True, nullable=False)

    # Hash of the full key. Unique so lookup-on-auth is a single indexed hit.
    key_hash: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)

    # Soft state for the key. We revoke rather than delete to keep an audit trail.
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Last time the key successfully authenticated; helps spot stale/unused keys.
    last_used_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    tenant: Mapped["Tenant"] = relationship(back_populates="api_keys")
