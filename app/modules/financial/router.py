from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.core.enums import ChargeStatus, SuspenseStatus
from app.modules.financial import service 
from app.modules.financial.schemas import (
    ChargeCreate,
    ChargeRead,
    FeeCalculationAutoRequest,
    PaymentCreate,
    PaymentRead,
    SuspenseCreate,
    SuspenseRead,
    SuspenseAllocate,
    StkPushCreate,
    MpesaStkRequestRead,
    AutoAllocateCreate,
    AutoAllocateResult,
    ReminderRunRequest,
    ReminderRunResult,
    FeeCalculationRequest,
    FeeCalculationResult,
    FeeCalculationAutoRequest,
    FeeInvoiceStatusUpdate,
    FeeInvoiceCreate,
    FeeInvoiceRead,
)
from app.modules.registry.models import User

router = APIRouter(prefix="/financial", tags=["financial"])


@router.post("/charges", response_model=ChargeRead, status_code=status.HTTP_201_CREATED)
async def create_charge(
    data: ChargeCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.create_charge(db, data, current_user.id)


@router.get("/charges", response_model=list[ChargeRead])
async def list_charges(
    estate_id: UUID | None = Query(None),
    house_id: UUID | None = Query(None),
    status: ChargeStatus | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_charges(
        db, estate_id=estate_id, house_id=house_id, status=status
    )


@router.get("/charges/{charge_id}", response_model=ChargeRead)
async def get_charge(
    charge_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.get_charge(db, charge_id)


@router.patch("/charges/{charge_id}/cancel", response_model=ChargeRead)
async def cancel_charge(
    charge_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.cancel_charge(db, charge_id)


@router.post(
    "/payments", response_model=PaymentRead, status_code=status.HTTP_201_CREATED
)
async def record_payment(
    data: PaymentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.record_payment(db, data, current_user.id)


@router.get("/payments", response_model=list[PaymentRead])
async def list_payments(
    estate_id: UUID | None = Query(None),
    house_id: UUID | None = Query(None),
    charge_id: UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_payments(
        db, estate_id=estate_id, house_id=house_id, charge_id=charge_id
    )


@router.post(
    "/suspense", response_model=SuspenseRead, status_code=status.HTTP_201_CREATED
)
async def create_suspense(
    data: SuspenseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.create_suspense(db, data, current_user.id)


@router.get("/suspense", response_model=list[SuspenseRead])
async def list_suspense(
    estate_id: UUID | None = Query(None),
    status: SuspenseStatus | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_suspense(db, estate_id=estate_id, status=status)


@router.post("/suspense/{suspense_id}/allocate", response_model=SuspenseRead)
async def allocate_suspense(
    suspense_id: UUID,
    data: SuspenseAllocate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.allocate_suspense(
        db, suspense_id, data, current_user.id
    )


@router.post(
    "/mpesa/stk",
    response_model=MpesaStkRequestRead,
    status_code=status.HTTP_201_CREATED,
)
async def initiate_stk(
    data: StkPushCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.initiate_stk(db, data, current_user.id)


@router.post("/mpesa/callback")
async def mpesa_callback(
    payload: dict,
    db: AsyncSession = Depends(get_db),
):
    return await service.handle_mpesa_callback(db, payload)


@router.post("/mpesa/mock-success/{checkout_request_id}")
async def mock_stk_success(
    checkout_request_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.mock_stk_success(db, checkout_request_id)


@router.get("/mpesa/requests", response_model=list[MpesaStkRequestRead])
async def list_stk_requests(
    estate_id: UUID | None = Query(None),
    charge_id: UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.list_stk_requests(
        db, estate_id=estate_id, charge_id=charge_id
    )


@router.post(
    "/payments/auto-allocate",
    response_model=AutoAllocateResult,
    status_code=status.HTTP_201_CREATED,
)
async def auto_allocate(
    data: AutoAllocateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.auto_allocate(db, data, current_user.id)


@router.post("/houses/{house_id}/recompute-balance")
async def recompute_house_balance(
    house_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    balance = await service.recompute_house_balance(db, house_id)
    return {"house_id": house_id, "current_balance": balance}


@router.post(
    "/estates/{estate_id}/reminders/run",
    response_model=ReminderRunResult,
)
async def run_reminders(
    estate_id: UUID,
    body: ReminderRunRequest = ReminderRunRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.run_arrears_reminders(
        db, estate_id, zone_id=body.zone_id
    )


@router.post(
    "/charges/{charge_id}/resend-stk",
    response_model=MpesaStkRequestRead,
)
async def resend_stk(
    charge_id: UUID,
    phone: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.resend_stk_for_charge(
        db, charge_id, current_user.id, phone=phone
    )


@router.post(
    "/estates/{estate_id}/fee-calculation",
    response_model=FeeCalculationResult,
)
async def calculate_fee(
    estate_id: UUID,
    body: FeeCalculationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.calculate_fee_against_baseline(
        db, estate_id, body.collection_amount
    )


@router.post(
    "/estates/{estate_id}/fee-calculation/auto",
    response_model=FeeCalculationResult,
)
async def calculate_fee_auto(
    estate_id: UUID,
    body: FeeCalculationAutoRequest = FeeCalculationAutoRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.calculate_fee_from_payments(
        db,
        estate_id,
        period_start=body.period_start,
        period_end=body.period_end,
    )


@router.post(
    "/estates/{estate_id}/fee-invoices",
    response_model=FeeInvoiceRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_fee_invoice(
    estate_id: UUID,
    data: FeeInvoiceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.create_fee_invoice(
        db, estate_id, data, created_by=current_user.id
    )


@router.get(
    "/estates/{estate_id}/fee-invoices",
    response_model=list[FeeInvoiceRead],
)
async def list_fee_invoices(
    estate_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.list_fee_invoices(db, estate_id)


@router.patch(
    "/fee-invoices/{invoice_id}/status",
    response_model=FeeInvoiceRead,
)
async def update_fee_invoice_status(
    invoice_id: UUID,
    data: FeeInvoiceStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.update_fee_invoice_status(db, invoice_id, data.status)


@router.post(
    "/estates/{estate_id}/fee-invoices/auto",
    response_model=FeeInvoiceRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_fee_invoice_auto(
    estate_id: UUID,
    body: FeeCalculationAutoRequest = FeeCalculationAutoRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.create_fee_invoice_from_payments(
        db,
        estate_id,
        period_start=body.period_start,
        period_end=body.period_end,
        created_by=current_user.id,
    )


@router.post("/charges/backfill-kra-split")
async def backfill_kra_split(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return await service.backfill_kra_split(db)