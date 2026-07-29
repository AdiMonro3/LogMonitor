import enum
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from app.core.config import settings
from app.model.anomaly_log import anomaly_log
from app.model.base import Base, utcnow

if TYPE_CHECKING:
    from app.model.anomaly import Anomaly
    from app.model.tenant import Tenant


class LogLevel(str, enum.Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Log(Base):
    """A single ingested log line. This is the highest-volume table, so the
    primary key is a BigInteger and `created_at` is tracked explicitly."""

    __tablename__ = "logs"

    # HNSW index for fast approximate nearest-neighbour semantic search. Emitted
    # only on Postgres (pgvector) — skipped on SQLite, which has no vector type.
    __table_args__ = (
        Index(
            "ix_logs_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ).ddl_if(dialect="postgresql"),
    )

    # BigInteger PK: log tables can exceed the 2.1B row limit of a 32-bit int.
    # On SQLite (the local default DB) a BIGINT PK is *not* the autoincrementing
    # ROWID alias, so it won't auto-assign ids; fall back to Integer there while
    # keeping true BIGINT on Postgres (the production target).
    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True
    )

    # Which tenant this log belongs to; indexed because every query filters on it.
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # When the event actually happened (sent by the client). Indexed for time-range
    # queries and dashboards. Distinct from ingestion time below.
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False
    )

    # Severity, constrained to a fixed set so filtering ("show me ERRORs") is reliable.
    level: Mapped[LogLevel] = mapped_column(
        Enum(LogLevel), default=LogLevel.INFO, index=True, nullable=False
    )

    # The service/host/component that emitted the line (e.g. "auth-service").
    source: Mapped[str] = mapped_column(String(255), index=True, nullable=False)

    # Correlation id shared by every log from a single HTTP request, so all the
    # lines of one request (across services) can be pulled together. Nullable
    # because not every emitter sets one. Indexed for fast correlation lookups.
    request_id: Mapped[Optional[str]] = mapped_column(
        String(64), index=True, nullable=True
    )

    # The actual log text. Text (not String) because messages have no fixed length.
    message: Mapped[str] = mapped_column(Text, nullable=False)

    # Arbitrary structured context the client attaches (user id, host, trace ids…).
    # Named `meta` on the model because SQLAlchemy reserves the `metadata` attribute;
    # the DB column and the API field are both called "metadata". JSONB on Postgres
    # (indexable), plain JSON on SQLite.
    meta: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSON().with_variant(JSONB, "postgresql"), nullable=True
    )

    # Semantic-search embedding of `message` (Voyage). pgvector column on
    # Postgres; degrades to Text on SQLite (tests) so create_all still works —
    # semantic search itself only runs on Postgres. Nullable: back-filled on
    # ingest only when embeddings are configured.
    embedding: Mapped[Optional[list[float]]] = mapped_column(
        Vector(settings.EMBEDDING_DIM).with_variant(Text, "sqlite"), nullable=True
    )

    # When *we* received and stored it; useful for detecting ingestion lag.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    tenant: Mapped["Tenant"] = relationship(back_populates="logs")
    # Many-to-many: a single log line may contribute to several anomalies, and an
    # anomaly is usually derived from many logs (joined via the anomaly_log table).
    anomalies: Mapped[list["Anomaly"]] = relationship(
        secondary=anomaly_log, back_populates="logs"
    )
