from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.enums import AlertType, AlertStatus


class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    incident_id: UUID | None = None
    target_user_id: UUID | None = None
    alert_type: AlertType
    status: AlertStatus
    title: str
    message: str | None = None
    is_emergency: bool
    created_at: datetime
    acknowledged_at: datetime | None = None
    escalated_at: datetime | None = None
    is_test_alert: bool =  False
    false_alarm_tagged_at: datetime | None = None
    false_alarm_tagged_by: UUID | None = None


class AlertAcknowledge(BaseModel):
    pass  # no body needed; just the action


class GuardShiftCheckIn(BaseModel):
    estate_id: UUID


class GuardShiftRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    guard_user_id: UUID
    checked_in_at: datetime
    checked_out_at: datetime | None = None
    created_at: datetime


class FalseAlarmTeg(BaseModel):
    pass  # no body needed; we record the current user + timestamp
