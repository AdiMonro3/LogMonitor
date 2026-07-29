from datetime import datetime
from typing import Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.model.log import LogLevel


class LogBase(BaseModel):
    """Fields shared by incoming and outgoing log representations."""

    timestamp: datetime
    level: LogLevel = LogLevel.INFO
    source: str = Field(min_length=1, max_length=255)
    message: str = Field(min_length=1)
    request_id: Optional[str] = Field(default=None, max_length=64)
    # Exposed in the API as "metadata" but stored under the model's `meta` attribute
    # (SQLAlchemy reserves `metadata`). Accepts either key on input; the "meta" alias
    # is listed first so ORM serialization reads `.meta`, never SQLAlchemy's MetaData.
    meta: Optional[dict] = Field(
        default=None,
        validation_alias=AliasChoices("meta", "metadata"),
        serialization_alias="metadata",
    )


class LogCreate(LogBase):
    """A single log line as received from a client. `tenant_id` is intentionally
    absent — it is derived from the authenticating API key, never trusted from
    the request body."""


class LogBatchCreate(BaseModel):
    """Bulk ingestion payload — the common shape sent by log shippers."""

    logs: list[LogCreate] = Field(min_length=1)


class LogRead(LogBase):
    """A log as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    created_at: datetime
