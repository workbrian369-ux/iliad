from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.core.enums import AlertStatus
from app.modules.alerts import service
from app.modules.alerts.schemas import AlertRead, GuardShiftCheckIn, GuardShiftRead
from app.modules.registry.models import User

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertRead])
async def list_alerts(
    estate_id: UUID | None = Query(None),
    status: AlertStatus | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_alerts(db, estate_id=estate_id, status=status)


@router.get("/{alert_id}", response_model=AlertRead)
async def get_alert(
    alert_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.get_alert(db, alert_id)


@router.patch("/{alert_id}/acknowledge", response_model=AlertRead)
async def acknowledge_alert(
    alert_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.acknowledge_alert(db, alert_id)


@router.patch("/{alert_id}/escalate", response_model=AlertRead)
async def escalate_alert(
    alert_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    # ### A: admin can escalatean unacknowledge alert
    return await service.escalate_alert(db, alert_id)


@router.post("/shifts/check-in", response_model=GuardShiftRead, status_code=201)
async def check_in(
    data: GuardShiftCheckIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.check_in_guard(db, data.estate_id, current_user.id)


@router.post("/shifts/check-out", response_model=GuardShiftRead)
async def check_out(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.check_out_guard(db, current_user.id)


@router.get("/shifts/active", response_model=list[GuardShiftRead])
async def active_shifts(
    estate_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_active_shifts(db, estate_id)


@router.post("/{alert_id}/tag-false-alarm", response_model=AlertRead)
async def tag_false_alarm(
    alert_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.tag_false_alarm(db, alert_id, current_user.id)