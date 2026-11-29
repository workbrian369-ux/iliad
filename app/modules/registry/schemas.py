from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from decimal import Decimal

from app.core.enums import HouseStatus, UserRole


class UserBase(BaseModel):
    phone: str
    full_name: str
    email: str | None = None
    role: UserRole


class UserCreate(UserBase):
    password: str


class UserRead(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID | None
    is_active: bool
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: str | None = None
    jti: str | None = None


# ------- Estate -----
class EstateBase(BaseModel):
    name: str
    slug: str
    paybill_shortcode: str | None = None
    

class EstateCreate(EstateBase):
    pass


class EstateRead(EstateBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_active: bool
    created_at: datetime
    fee_share_rate: Decimal | None = None
    fee_floor: Decimal | None = None
    fee_ceiling: Decimal | None = None



class EstateFeeConfigUpdate(BaseModel):
    fee_share_rate: Decimal | None = None
    fee_floor: Decimal | None = None
    fee_ceiling: Decimal | None = None


# ------- House -----
class HouseBase(BaseModel):
    house_number: str
    status: HouseStatus = HouseStatus.OCCUPIED


class HouseCreate(HouseBase):
    estate_id: UUID


class HouseRead(HouseBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    estate_id: UUID
    zone_id: UUID | None = None
    current_balance: Decimal
    created_at: datetime


# ----- House Membership -----
class HouseMembershipBase(BaseModel):
    is_primary: bool = False
    can_report: bool = True
    can_pay: bool = True



class HouseMembershipCreate(HouseMembershipBase):
    house_id: UUID
    user_id: UUID



class HouseMembershipRead(HouseMembershipBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    house_id: UUID
    user_id: UUID
    moved_in_at: datetime
    moved_out_at: datetime | None = None


#------ Zone -----
class ZoneBase(BaseModel):
    name: str
    code: str | None = None


class ZoneCreate(ZoneBase):
    pass


class ZoneRead(ZoneBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    is_active: bool
    created_at: datetime


class HouseZoneAssign(BaseModel):
    zone_id: UUID


# ------- Estate Baseline -----
class EstateBaselineCreate(BaseModel):
    baseline_amount: Decimal
    denominator_count: int
    period_start: datetime | None = None
    period_end: datetime | None = None
    note: str | None = None



class EstateBaselineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    baseline_amount: Decimal
    denominator_count: int
    period_start: datetime | None = None
    period_end: datetime | None = None
    note: str | None = None
    is_active: bool
    frozen_at: datetime
    frozen_by: UUID | None = None
    created_at: datetime