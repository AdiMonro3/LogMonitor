import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.model.anomaly_log import anomaly_log
from app.model.base import Base, utcnow

if TYPE_CHECKING:
    from app.model.alert import Alert
    from app.model.log import Log
    from app.model.tenant import Tenant


class AnomalySeverity(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Anomaly(Base):
    """An AI-detected irregularity tied to a specific log line — e.g. an unusual
    error spike or a never-seen-before message. Produced by the analysis pipeline."""

    __tablename__ = "anomalies"

    id: Mapped[int] = mapped_column(primary_key=True)

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # The service/component the anomaly concerns (e.g. "auth-service"). Stored
    # directly because an anomaly spans many logs rather than a single one.
    service: Mapped[str] = mapped_column(String(255), index=True, nullable=False)

    # Model confidence (e.g. 0.0–1.0). Used for ranking & thresholds.
    confidence: Mapped[float] = mapped_column(Float, nullable=False)

    # Bucketed severity for quick filtering, derived from the score.
    severity: Mapped[AnomalySeverity] = mapped_column(
        Enum(AnomalySeverity), default=AnomalySeverity.LOW, index=True, nullable=False
    )

    # Human-readable AI explanation of *why* this was flagged.
    summary: Mapped[str] = mapped_column(Text, nullable=False)

    # When the detector flagged it (may lag behind the log's own timestamp).
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True, nullable=False
    )

    tenant: Mapped["Tenant"] = relationship(back_populates="anomalies")
    # Many-to-many: the set of logs that contributed to this anomaly.
    logs: Mapped[list["Log"]] = relationship(
        secondary=anomaly_log, back_populates="anomalies"
    )
    # One anomaly may fan out into several alerts (Slack, email, …).
    alerts: Mapped[list["Alert"]] = relationship(back_populates="anomaly")
