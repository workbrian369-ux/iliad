from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import IncidentStatus, IncidentPriority
from app.modules.incident.models import Incident
from app.modules.incident.schemas import IncidentCreate, IncidentClose
from app.modules.registry.models import Estate, House, User
from app.modules.alerts.service import create_alert_for_incident


async def create_incident(
    db: AsyncSession,
    incident_in: IncidentCreate,
    reported_by_id: UUID
) -> Incident:
    # Validate estate
    result = await db.execute(select(Estate).where(Estate.id == incident_in.estate_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Estate not found")

    # validate if house is provided
    if incident_in.house_id:
        result = await db.execute(
            select(House).where(
                House.id == incident_in.house_id,
                House.estate_id == incident_in.estate_id
                )
        )
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="House not found in this estate")

    incident = Incident(
        estate_id=incident_in.estate_id,
        house_id=incident_in.house_id,
        reported_by_id=reported_by_id,
        title=incident_in.title,
        description=incident_in.description,
        category=incident_in.category,
        priority=incident_in.priority,
        is_emergency=incident_in.is_emergency,
        location_notes=incident_in.location_notes,
        status=IncidentStatus.REPORTED,
    )
    db.add(incident)
    await db.commit()
    await db.refresh(incident)
    await create_alert_for_incident(db, incident)
    
    return incident


async def list_incidents(
    db: AsyncSession,
    estate_id: UUID | None = None,
    status: IncidentStatus | None = None,
    priority: IncidentPriority | None = None,
    assigned_to_id: UUID | None = None,
    reported_by_id: UUID | None = None,
) -> list[Incident]:
    # ### C: extended filters (estates, status, priority, assigned_to, reported_by)
    query = select(Incident).order_by(Incident.created_at.desc())

    if estate_id:
        query = query.where(Incident.estate_id == estate_id)
    if status:
        query = query.where(Incident.status == status)
    if priority:
        query = query.where(Incident.priority == priority)
    if assigned_to_id:
        query = query.where(Incident.assigned_to_id == assigned_to_id)
    if reported_by_id:
        query = query.where(Incident.reported_by_id == reported_by_id)

    result = await db.execute(query)
    return list(result.scalars().all())


async def list_my_incidents(
        db: AsyncSession,
        user_id: UUID,
) -> list[Incident]:
    # ### C: incidents reported by OR assigned to the current user
    query = (
        select(Incident)
        .where(
            (Incident.reported_by_id == user_id)
            | (Incident.assigned_to_id == user_id)
        )
        .order_by(Incident.created_at.desc())
    )
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_incident(db: AsyncSession, incident_id: UUID) -> Incident:
    result = await db.execute(select(Incident).where(Incident.id == incident_id))
    incident = result.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


async def update_incident_status(
    db: AsyncSession,
    incident_id: UUID,
    new_status: IncidentStatus
) -> Incident:
    incident = await get_incident(db, incident_id)

    if incident.closed_at is not None:
        raise HTTPException(
            status_code=400,
            detail="Incident is closed. Outcome fields are immutable."
        )

    incident.status = new_status
    if new_status in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED):
        incident.resolved_at = datetime.now(timezone.utc)
    
    await db.commit()
    await db.refresh(incident)
    return incident


async def assign_incident(
    db: AsyncSession,
    incident_id: UUID,
    assigned_to_id: UUID,
) -> Incident:
    # Validate the user exists
    result = await db.execute(select(User).where(User.id == assigned_to_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="User not found")

    # ensure incident exists
    await get_incident(db, incident_id)

    # explicit update (guarantees the change is written)
    await db.execute(
        update(Incident)
        .where(Incident.id == incident_id)
        .values(assigned_to_id=assigned_to_id)
    )
    await db.commit()
    db.expire_all()

    incident = await get_incident(db, incident_id)
    print("DEBUG assigned_to_id =", incident.assigned_to_id)
    return incident

async def close_incident(
        db: AsyncSession,
        incident_id: UUID,
        follow_up_notes: str | None = None,
        ob_number: str | None = None,
) -> Incident:
    incident = await get_incident(db, incident_id)

    if incident.closed_at is not None:
        raise HTTPException(status_code=400, detail="Incident is already closed")

    now = datetime.now(timezone.utc)
    incident.closed_at = now
    incident.resolved_at = incident.resolved_at or now
    incident.status = IncidentStatus.CLOSED

    if follow_up_notes is not None:
        incident.follow_up_notes = follow_up_notes
    if ob_number is not None:
        incident.ob_number = ob_number

    await db.commit()
    await db.refresh(incident)
    return incident


async def get_layer2_packet(
    db: AsyncSession,
    incident_id: UUID,
) -> Incident:
    incident = await get_incident(db, incident_id)
    return incident