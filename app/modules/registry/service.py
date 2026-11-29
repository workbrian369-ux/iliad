from uuid import UUID

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.financial.schemas import FeeCalculationResult
from app.modules.registry.models import Estate, House, HouseMembership, User, Zone, EstateBaseline
from app.modules.registry.schemas import (
    EstateCreate,
    HouseCreate,
    HouseMembershipCreate,
    ZoneCreate,
    HouseZoneAssign,
    EstateBaselineCreate,
    EstateBaselineRead,
)
from decimal import Decimal


async def create_estate(db: AsyncSession, estate_in: EstateCreate) -> Estate:
    # Check slug uniqueness
    result = await db.execute(select(Estate).where(Estate.slug == estate_in.slug))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Estate slug already exists")

    estate = Estate(
        name=estate_in.name,
        slug=estate_in.slug,
        paybill_shortcode=estate_in.paybill_shortcode,
    )
    db.add(estate)
    await db.commit()
    await db.refresh(estate)
    return estate


async def list_estates(db: AsyncSession) -> list[Estate]:
    result = await db.execute(select(Estate).order_by(Estate.created_at.desc()))
    return list(result.scalars().all())


async def get_estate(db: AsyncSession, estate_id: UUID) -> Estate:
    result = await db.execute(select(Estate).where(Estate.id == estate_id))
    estate = result.scalar_one_or_none()
    if not estate:
        raise HTTPException(status_code=404, detail="Estate not found")
    return estate


async def create_house(db: AsyncSession, house_in: HouseCreate) -> House:
    # Ensure estate exists
    await get_estate(db, house_in.estate_id)

    # Check unique house_number per estate
    result = await db.execute(
        select(House).where(
            House.estate_id == house_in.estate_id,
            House.house_number == house_in.house_number,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail="House number already exists in this estate",
        )

    house = House(
        estate_id=house_in.estate_id,
        house_number=house_in.house_number,
        status=house_in.status,
    )
    db.add(house)
    await db.commit()
    await db.refresh(house)
    return house


async def list_houses_by_estate(db: AsyncSession, estate_id: UUID) -> list[House]:
    await get_estate(db, estate_id)
    result = await db.execute(
        select(House).where(House.estate_id == estate_id).order_by(House.house_number)
    )
    return list(result.scalars().all())


async def create_membership(
        db: AsyncSession, membership_in: HouseMembershipCreate
) -> HouseMembership:
    # Ensure house exist
    result = await db.execute(select(House).where(House.id == membership_in.house_id))
    house = result.scalar_one_or_none()
    if not house:
        raise HTTPException(status_code=404, detail="House not found")

    # Ensure user exist
    result = await db.execute(select(User).where(User.id == membership_in.user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Enforce single primary resident rule
    if membership_in.is_primary:
        result = await db.execute(
            select(HouseMembership).where(
                HouseMembership.house_id == membership_in.house_id,
                HouseMembership.is_primary == True,
                HouseMembership.moved_out_at.is_(None)
            )
        )
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=400,
                detail="This house already has a primary resident",
            )

    membership = HouseMembership(
        house_id=membership_in.house_id,
        user_id=membership_in.user_id,
        is_primary=membership_in.is_primary,
        can_report=membership_in.can_report,
        can_pay=membership_in.can_pay,
    )
    db.add(membership)
    await db.commit()
    await db.refresh(membership)
    return membership


async def list_memberships_by_house(
        db: AsyncSession, house_id: UUID
) -> list[HouseMembership]:
    result = await db.execute(
        select(HouseMembership)
        .where(
            HouseMembership.house_id == house_id,
            HouseMembership.moved_out_at.is_(None)
        )
        .order_by(HouseMembership.moved_in_at.desc())
    )
    return list(result.scalars().all())


async def move_out_membership(
        db: AsyncSession, membership_id: UUID
) -> HouseMembership:
    result = await db.execute(
        select(HouseMembership).where(HouseMembership.id == membership_id)
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")

    if membership.moved_out_at is not None:
        raise HTTPException(status_code=400, detail="Membership already moved out")

    membership.moved_out_at = datetime.utcnow(timezone.utc)
    membership.is_primary = False # Primary status is removed on move-out
    
    await db.commit()
    await db.refresh(membership)
    return membership


async def create_zone(db: AsyncSession, estate_id: UUID, zone_in: ZoneCreate) -> Zone:
    await get_estate(db, estate_id)

    # Unique name within estate
    result = await db.execute(
        select(Zone).where(Zone.estate_id == estate_id, Zone.name == zone_in.name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Zone '{zone_in.name}' already exists in this estate",
        )

    zone = Zone(
        estate_id=estate_id,
        name=zone_in.name,
        code=zone_in.code,
    )
    db.add(zone)
    await db.commit()
    await db.refresh(zone)
    return zone


async def list_zones_by_estate(db: AsyncSession, estate_id: UUID) -> list[Zone]:
    await get_estate(db, estate_id)
    result = await db.execute(
        select(Zone).where(Zone.estate_id == estate_id).order_by(Zone.name)
    )
    return list(result.scalars().all())


async def assign_house_to_zone(
        db: AsyncSession, house_id: UUID, zone_id: UUID
) -> House:
    result = await db.execute(select(House).where(House.id == house_id))
    house = result.scalar_one_or_none()
    if not house:
        raise HTTPException(status_code=404, detail="House not found")

    # Ensure zone exists
    result = await db.execute(select(Zone).where(Zone.id == zone_id))
    zone = result.scalar_one_or_none()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")

    # Ensure both belong to the same estate
    if house.estate_id != zone.estate_id:
        raise HTTPException(
            status_code=400,
            detail="House and Zone must belong to the same estate",
        )

    house.zone_id = zone_id
    await db.commit()
    await db.refresh(house)
    return house


async def freeze_baseline(
        db: AsyncSession, 
        estate_id: UUID, 
        data: EstateBaselineCreate,
        frozen_by: UUID | None = None
) -> EstateBaseline:
    await get_estate(db, estate_id)

    # reject if an active baseline already exists
    result = await db.execute(
        select(EstateBaseline).where(
            EstateBaseline.estate_id == estate_id,
            EstateBaseline.is_active == True
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An active baseline already exists for this estate. Deactivate first if you need to re-freeze.",
        )

    baseline = EstateBaseline(
        estate_id=estate_id,
        baseline_amount=data.baseline_amount,
        denominator_count=data.denominator_count,
        period_start=data.period_start,
        period_end=data.period_end,
        note=data.note,
        frozen_by=frozen_by,
    )
    db.add(baseline)
    await db.commit()
    await db.refresh(baseline)
    return baseline


async def get_active_baseline(db: AsyncSession, estate_id: UUID) -> EstateBaseline:
    await get_estate(db, estate_id)

    result = await db.execute(
        select(EstateBaseline).where(
            EstateBaseline.estate_id == estate_id,
            EstateBaseline.is_active == True
        )
    )
    baseline = result.scalar_one_or_none()
    if not baseline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="No active baseline found for this estate",
        )
    return baseline

async def deactivate_zone(db: AsyncSession, zone_id: UUID) -> Zone:
    result = await db.execute(select(Zone).where(Zone.id == zone_id))
    zone = result.scalar_one_or_none()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")

    if not zone.is_active:
        raise HTTPException(status_code=400, detail="Zone is already inactive")

    zone.is_active = False
    await db.commit()
    await db.refresh(zone)
    return zone