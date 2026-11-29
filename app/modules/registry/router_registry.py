from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.modules.registry import service
from app.modules.registry.models import User
from app.modules.registry.schemas import (
    EstateCreate,
    EstateRead,
    HouseCreate,
    HouseRead,
    HouseMembershipCreate,
    HouseMembershipRead,
    ZoneCreate,
    ZoneRead,
    HouseZoneAssign,
    EstateFeeConfigUpdate,
    EstateBaselineCreate,
    EstateBaselineRead,
)

router = APIRouter(prefix="/registry", tags=["registry"])


@router.post("/estates", response_model=EstateRead, status_code=status.HTTP_201_CREATED)
async def create_estate(
    estate_in: EstateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.create_estate(db, estate_in)


@router.get("/estates", response_model=list[EstateRead])
async def list_estates(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_estates(db)


@router.get("/estates/{estate_id}", response_model=EstateRead)
async def get_estate(
    estate_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.get_estate(db, estate_id)


@router.post("/houses", response_model=HouseRead, status_code=status.HTTP_201_CREATED)
async def create_house(
    house_in: HouseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.create_house(db, house_in)


@router.get("/estates/{estate_id}/houses", response_model=list[HouseRead])
async def list_houses(
    estate_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.list_houses_by_estate(db, estate_id)


@router.post(
    "/memberships",
    response_model=HouseMembershipRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_membership(
    membership_in: HouseMembershipCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.create_membership(db, membership_in)


@router.get(
    "/houses/{house_id}/memberships",
    response_model=list[HouseMembershipRead]
)
async def list_memberships(
    house_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_memberships_by_house(db, house_id)


@router.post(
    "/memberships/{membership_id}/move-out",
    response_model=HouseMembershipRead,
)
async def move_out(
    membership_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.move_out_membership(db, membership_id)


@router.post(
    "/estates/{estate_id}/zones",
    response_model=ZoneRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_zone(
    estate_id: UUID,
    zone_in: ZoneCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.create_zone(db, estate_id, zone_in)


@router.get(
    "/estates/{estate_id}/zones",
    response_model=list[ZoneRead],
)
async def list_zones(
    estate_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_zones_by_estate(db, estate_id)


@router.post(
    "/house/{house_id}/zone",
    response_model=HouseRead,
)
async def assign_house_to_zone(
    house_id: UUID,
    body: HouseZoneAssign,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.assign_house_to_zone(db, house_id, body.zone_id)



@router.post(
    "/estates/{estate_id}/baselines",
    response_model=EstateBaselineRead,
    status_code=status.HTTP_201_CREATED,
)
async def freeze_baseline(
    estate_id: UUID,
    data: EstateBaselineCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.freeze_baseline(
        db, estate_id, data, frozen_by=current_user.id
    )


@router.get(
    "/estates/{estate_id}/baselines/active",
    response_model=EstateBaselineRead,
)
async def get_active_baseline(
    estate_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.get_active_baseline(db, estate_id)


@router.patch(
    "/estates/{estate_id}/fee-config",
    response_model=EstateRead,
)
async def update_fee_config(
    estate_id: UUID,
    data: EstateFeeConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    estate = await service.get_estate(db, estate_id) # or inline select
    if data.fee_share_rate is not None:
        estate.fee_share_rate = data.fee_share_rate
    if data.fee_floor is not None:
        estate.fee_floor = data.fee_floor
    if data.fee_ceiling is not None:
        estate.fee_ceiling = data.fee_ceiling
    await db.commit()
    await db.refresh(estate)
    return estate

@router.patch(
    "/zones/{zone_id}/deactivate",
    response_model=ZoneRead,
)
async def deactivate_zone(
    zone_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.deactivate_zone(db, zone_id)