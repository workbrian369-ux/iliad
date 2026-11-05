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


class IncidentStatusUpdate(BaseModel):
    status: IncidentStatus


class IncidentAssign(BaseModel):
    assigned_to_id: UUID
