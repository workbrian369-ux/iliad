from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import ChargeStatus, PaymentMethod, SuspenseStatus, MpesaRequestStatus


class ChargeCreate(BaseModel):
    estate_id: UUID
    house_id: UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    description: str
    due_date: date | None = None


class ChargeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    house_id: UUID
    amount: Decimal
    description: str
    due_date: date | None = None
    status: ChargeStatus
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime


class PaymentCreate(BaseModel):
    charge_id: UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    method: PaymentMethod
    reference: str | None = None


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    house_id: UUID
    charge_id: UUID
    amount: Decimal
    method: PaymentMethod
    reference: str | None = None
    paid_at: datetime
    recorded_by_user_id: UUID
    created_at: datetime


class SuspenseCreate(BaseModel):
    estate_id: UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    method: PaymentMethod
    reference: str | None = None
    note: str | None = None


class SuspenseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    amount: Decimal
    method: PaymentMethod
    reference: str | None = None
    note: str | None = None
    status: SuspenseStatus
    mapped_to_house_id: UUID | None = None
    mapped_to_charge: UUID | None = None
    mapped_by_user_id: UUID | None = None
    mapped_at: datetime | None = None
    recorded_by_user_id: UUID
    created_at: datetime


class SuspenseAllocate(BaseModel):
    charge_id: UUID


class StkPushCreate(BaseModel):
    charge_id: UUID
    phone: str


class MpesaStkRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    house_id: UUID
    charge_id: UUID
    phone: str
    amount: Decimal
    checkout_request_id: str | None = None
    merchant_request_id: str | None = None
    status: MpesaRequestStatus
    mpesa_receipt_number: str | None = None
    result_code: str | None = None
    result_desc: str | None = None
    initiated_by_user_id: UUID
    created_at: datetime
    updated_at: datetime


class AutoAllocateCreate(BaseModel):
    house_id: UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    method: PaymentMethod
    reference: str | None = None


class AutoAllocateResult(BaseModel):
    payments: list[PaymentRead]
    suspense: SuspenseRead | None = None
    total_applied: Decimal
    remainder: Decimal


class HouseBalanceRead(BaseModel):
    house_id: UUID
    current_balance: Decimal


class ChargeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    house_id: UUID
    amount: Decimal
    kra_amount: Decimal
    local_amount: Decimal
    description: str
    due_date: date | None = None
    status: ChargeStatus
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime


class ReminderRunRequest(BaseModel):
    zone_id: UUID | None = None # optional filter for A/B STYLE runs


class ReminderLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    house_id: UUID
    charge_ids: str | None = None
    recipient_user_id: UUID | None = None
    recipient_phone: str | None = None
    status: str
    channel: str
    message_preview: str | None = None
    created_at: datetime


class ReminderRunResult(BaseModel):
    total_houses_checked: int
    sent: int
    skipped_vacant: int
    skipped_no_arrears: int
    logs: list[ReminderLogRead]


class FeeCalculationRequest(BaseModel):
    collection_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class FeeCalculationResult(BaseModel):
    estate_id: UUID
    baseline_id: UUID
    baseline_amount: Decimal
    denominator_count: int
    collection_amount: Decimal
    uplift: Decimal
    share_rate: Decimal
    calculated_fee: Decimal
    floor_applied: Decimal
    ceiling_applied: Decimal | None = None
    note: str | None = None


class FeeCalculationAutoRequest(BaseModel):
    period_start: datetime | None = None
    period_end: datetime | None = None


class FeeInvoiceCreate(BaseModel):
    collection_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    period_start: datetime | None = None
    period_end: datetime | None = None
    note: str | None = None


class FeeInvoiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    estate_id: UUID
    baseline_id: UUID
    period_start: datetime | None = None
    period_end: datetime | None = None
    baseline_amount: Decimal
    collection_amount: Decimal
    uplift: Decimal
    share_rate: Decimal
    calculated_fee: Decimal
    status: str
    note: str | None = None
    created_by: UUID | None = None
    created_at: datetime
    updated_at: datetime


class FeeInvoiceStatusUpdate(BaseModel):
    status: str  # issued | paid | cancelled