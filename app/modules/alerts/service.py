from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AlertType, AlertStatus, IncidentPriority
from app.modules.alerts.models import Alert, GuardShift
from app.modules.incident.models import Incident


async def create_alert_for_incident(
    db: AsyncSession,
    incident: Incident,
) -> Alert | None:
    """# ### B. target assigned user when available, else estate-wide."""
    if not (incident.is_emergency or incident.priority == IncidentPriority.CRITICAL):
        return None

    alert = Alert(
        estate_id=incident.estate_id,
        incident_id=incident.id,
        target_user_id=incident.assigned_to_id, # may be None
        alert_type=AlertType.INCIDENT_CREATED,
        status=AlertStatus.PENDING,
        title=f"Incident: {incident.title}",
        message=incident.description,
        is_emergency=incident.is_emergency or incident.priority == IncidentPriority.CRITICAL,
    )
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    return alert


async def list_alerts(
    db: AsyncSession,
    estate_id: UUID | None = None,
    status: AlertStatus | None = None,
) -> list[Alert]:
    query = select(Alert).order_by(Alert.created_at.desc())
    if estate_id:
        query = query.where(Alert.estate_id == estate_id)
    if status:
        query = query.where(Alert.status == status)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_alert(db: AsyncSession, alert_id: UUID) -> Alert:
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


async def acknowledge_alert(db: AsyncSession, alert_id: UUID) -> Alert:
    alert = await get_alert(db, alert_id)
    alert.status = AlertStatus.ACKNOWLEDGED
    alert.acknowledged_at = datetime.now(timezone.utc)
    await db.commit()
    db.expire_all()
    return await get_alert(db, alert_id)


async def escalate_alert(db: AsyncSession, alert_id: UUID) -> Alert:
    # ### A: manual escalation of acknowledged alerts
    alert = await get_alert(db, alert_id)

    if alert.status == AlertStatus.ACKNOWLEDGED:
        raise HTTPException(status_code=400, detail="Cannot escalate an acknowledged alert")
    if alert.status == AlertStatus.ESCALATED:
        raise HTTPException(status_code=400, detail="Alert already esclated")

    alert.status = AlertStatus.ESCALATED
    alert.escalated_at = datetime.now(timezone.utc)
    await db.commit()
    db.expire_all()
    return await get_alert(db, alert_id)


async def check_in_guard(
    db: AsyncSession,
    estate_id: UUID,
    guard_user_id: UUID,
) -> GuardShift:
    # Prevent double check-in
    result = await db.execute(
        select(GuardShift).where(
            GuardShift.guard_user_id == guard_user_id,
            GuardShift.checked_out_at.is_(None),
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail="Guard already has an open shift. Check out first.",
        )

    shift = GuardShift(
        estate_id=estate_id,
        guard_user_id=guard_user_id,
    )
    db.add(shift)
    await db.commit()
    await db.refresh(shift)
    return shift


async def check_out_guard(
    db: AsyncSession,
    guard_user_id: UUID,
) -> GuardShift:
    result = await db.execute(
        select(GuardShift).where(
            GuardShift.guard_user_id == guard_user_id,
            GuardShift.checked_out_at.is_(None),
        )
    )
    shift = result.scalar_one_or_none()
    if not shift:
        raise HTTPException(status_code=400, detail="No open shift found for this guard")

    shift.checked_out_at = datetime.utcnow()
    await db.commit()
    await db.refresh(shift)
    return shift


async def list_active_shifts(
    db: AsyncSession,
    estate_id: UUID | None = None,
) -> list[GuardShift]:
    query = select(GuardShift).where(GuardShift.checked_out_at.is_(None))
    if estate_id:
        query = query.where(GuardShift.estate_id == estate_id)
    result = await db.execute(query.order_by(GuardShift.checked_in_at.desc()))
    return list(result.scalars().all())


async def tag_false_alarm(
    db: AsyncSession,
    alert_id: UUID,
    tagged_by: UUID,
) -> Alert:
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    if alert.false_alarm_tagged_at is not None:
        raise HTTPException(status_code=400, detail="Alert already tagged as false alarm")

    alert.false_alarm_tagged_at = datetime.utcnow()
    alert.false_alarm_tagged_by = tagged_by
    await db.commit()
    await db.refresh(alert)
    return alert