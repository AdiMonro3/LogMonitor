import enum
from typing import TYPE_CHECKING

from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.model.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.model.anomaly import Anomaly
    from app.model.api_key import ApiKey
    from app.model.log import Log


class TenantPlan(str, enum.Enum):
    FREE = "FREE"
    PRO = "PRO"
    ENTERPRISE = "ENTERPRISE"


class Tenant(Base, TimestampMixin):
    """An isolated customer/workspace. Everything else hangs off a tenant so
    one deployment can serve many organizations without their data mixing."""

    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Human-readable display name shown in the UI.
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # URL/identifier-safe handle, unique across the system (e.g. "acme-corp").
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)

    # Subscription tier; drives rate limits, storage quotas, and AI quotas.
    plan: Mapped[TenantPlan] = mapped_column(
        Enum(TenantPlan), default=TenantPlan.FREE, nullable=False
    )

    # One tenant owns many of each child record.
    logs: Mapped[list["Log"]] = relationship(back_populates="tenant")
    api_keys: Mapped[list["ApiKey"]] = relationship(back_populates="tenant")
    anomalies: Mapped[list["Anomaly"]] = relationship(back_populates="tenant")
    # Note: alerts reach a tenant transitively via Anomaly, so there's no direct
    # Tenant.alerts relationship (Alert has no tenant_id).
