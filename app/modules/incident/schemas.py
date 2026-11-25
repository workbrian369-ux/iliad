from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.enums import IncidentCategory, IncidentPriority, IncidentStatus


class IncidentBase(BaseModel):
    title: str
    description: str | None = None
    category: IncidentCategory
    priority: IncidentPriority = IncidentPriority.MEDIUM
    is_emergency: bool = False
    location_notes: str | None = None
    house_id: UUID | None = None


class IncidentCreate(IncidentBase):
    estate_id: UUID


class IncidentRead(IncidentBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    reported_by_id: UUID
    assigned_to_id: UUID | None = None
    status: IncidentStatus
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    follow_up_notes: str | None = None
    ob_number: str | None = None


class IncidentStatusUpdate(BaseModel):
    status: IncidentStatus


class IncidentAssign(BaseModel):
    assigned_to_id: UUID


class IncidentClose(BaseModel):
    follow_up_notes: str | None = None
    ob_number: str | None = None


class Layer2Packet(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_id: UUID
    title: str
    category: IncidentCategory
    priority: IncidentPriority
    status: IncidentStatus
    is_emergency: bool
    description: str | None = None
    location_notes: str | None = None
    reported_by_id: UUID
    assigned_to_id: UUID | None = None
    created_at: datetime
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    follow_up_notes: str | None = None
    ob_number: str | None = None