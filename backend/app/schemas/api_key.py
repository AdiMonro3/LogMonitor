from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class ApiKeyRead(BaseModel):
    """Safe representation — never includes the key hash or the raw key."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    prefix: str
    revoked: bool
    last_used_at: Optional[datetime]
    created_at: datetime


class ApiKeyCreatedResponse(ApiKeyRead):
    """Returned only once, at creation time — carries the plaintext key, which
    is never persisted or shown again."""

    key: str
