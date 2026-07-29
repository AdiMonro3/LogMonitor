from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.model.alert import AlertChannel, AlertStatus


class AlertBase(BaseModel):
    anomaly_id: int
    channel: AlertChannel = AlertChannel.SLACK
    target: str = Field(min_length=1, max_length=512)


class AlertCreate(AlertBase):
    pass


class AlertRead(AlertBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: AlertStatus
    sent_at: Optional[datetime]
    error: Optional[str]
    created_at: datetime
