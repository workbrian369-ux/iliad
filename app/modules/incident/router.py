from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.core.enums import IncidentStatus, IncidentPriority
from app.modules.incident import service
from app.modules.incident.schemas import(
    IncidentAssign,
    IncidentCreate,
    IncidentRead,
    IncidentStatusUpdate,
    IncidentClose
)
from app.modules.registry.models import User

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.post("", response_model=IncidentRead, status_code=status.HTTP_201_CREATED)
async def create_incident(
    incident_in: IncidentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Any Authenticated user can report an incident."""
    return await service.create_incident(db, incident_in, current_user.id)


@router.get("", response_model=list[IncidentRead])
async def list_incident(
    estate_id: UUID | None = Query(None),
    status: IncidentStatus | None = Query(None),
    priority: IncidentPriority | None = Query(None),
    assigned_to_id: UUID | None = Query(None),
    reported_by_id: UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # ### C: list with optinal filters
    return await service.list_incidents(
        db,
        estate_id=estate_id,
        status=status,
        priority=priority,
        assigned_to_id=assigned_to_id,
        reported_by_id=reported_by_id,
    )


@router.get("/mine", response_model=list[IncidentRead])
async def list_my_incidents(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # ### C: shortcuts - incidents I reported or that are assigned to me
    return await service.list_my_incidents(db, current_user.id)


@router.get("/{incident_id}", response_model=IncidentRead)
async def get_incident(
    incident_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.get_incident(db, incident_id)


@router.patch("/{incident}/status", response_model=IncidentRead)
async def update_status(
    incident_id: UUID,
    status_in: IncidentStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),   # Admin/tech/guard later
):
    return await service.update_incident_status(db, incident_id, status_in.status)


@router.patch("/{incident_id}/assign", response_model=IncidentRead)
async def update_status(
    incident_id: UUID,
    assign_in: IncidentAssign,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.assign_incident(db, incident_id, assign_in.assigned_to_id)


@router.patch(
    "/incidents/{incident_id}/close",
    response_model=IncidentRead,
)
async def close_incident_endpoint(
    incident_id: UUID,
    data: IncidentClose,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.close_incident(
        db,
        incident_id,
        follow_up_notes=data.follow_up_notes,
        ob_number=data.ob_number,
    )