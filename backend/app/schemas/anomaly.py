from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.model.anomaly import AnomalySeverity


class AnomalyBase(BaseModel):
    service: str = Field(min_length=1, max_length=255)
    confidence: float = Field(ge=0.0, le=1.0)
    severity: AnomalySeverity
    summary: str = Field(min_length=1)


class AnomalyCreate(AnomalyBase):
    # IDs of the logs that contributed to this anomaly; linked via the
    # anomaly_log junction table.
    log_ids: list[int] = Field(default_factory=list)


class AnomalyRead(AnomalyBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    detected_at: datetime
