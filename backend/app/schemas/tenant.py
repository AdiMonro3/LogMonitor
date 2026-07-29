from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.model.tenant import TenantPlan


class TenantBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")


class TenantCreate(TenantBase):
    plan: TenantPlan = TenantPlan.FREE


class TenantRead(TenantBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plan: TenantPlan
    created_at: datetime
