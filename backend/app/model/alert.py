import enum
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.model.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.model.anomaly import Anomaly


class AlertChannel(str, enum.Enum):
    SLACK = "SLACK"
    EMAIL = "EMAIL"
    WEBHOOK = "WEBHOOK"


class AlertStatus(str, enum.Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"


class Alert(Base, TimestampMixin):
    """A notification dispatched to an external destination (Slack, etc.) in
    response to an anomaly. Tracks delivery so we can retry failures."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)

    # The anomaly that caused this alert. Required — the owning tenant is reached
    # transitively through the anomaly, so we don't duplicate tenant_id here.
    anomaly_id: Mapped[int] = mapped_column(
        ForeignKey("anomalies.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # Where it goes; defaults to Slack since that's the first integration.
    channel: Mapped[AlertChannel] = mapped_column(
        Enum(AlertChannel), default=AlertChannel.SLACK, nullable=False
    )

    # Destination within the channel (Slack channel id, email address, webhook url).
    target: Mapped[str] = mapped_column(String(512), nullable=False)

    # Delivery lifecycle, indexed so a worker can poll for PENDING/FAILED rows.
    status: Mapped[AlertStatus] = mapped_column(
        Enum(AlertStatus), default=AlertStatus.PENDING, index=True, nullable=False
    )

    # When delivery actually succeeded; null until sent.
    sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Captured provider error on failure, for debugging/retries.
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    anomaly: Mapped["Anomaly"] = relationship(back_populates="alerts")
