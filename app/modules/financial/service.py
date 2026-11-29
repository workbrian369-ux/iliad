from decimal import Decimal
import uuid
from uuid import UUID
from datetime import datetime, timezone, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import ChargeStatus, SuspenseStatus, MpesaRequestStatus, PaymentMethod, HouseStatus
from app.core.config import settings
from app.modules.financial.models import Charge, Payment, SuspensePayment, MpesaStkRequest, ReminderLog, FeeInvoice
from app.modules.financial.mpesa_client import MpesaClient
from app.modules.financial.schemas import (
    ChargeCreate,
    PaymentCreate, 
    SuspenseCreate, 
    SuspenseAllocate, 
    StkPushCreate, 
    PaymentCreate, 
    AutoAllocateCreate, 
    AutoAllocateResult,
    PaymentCreate,
    ReminderLogRead,
    ReminderRunRequest,
    ReminderRunResult,
    StkPushCreate,
    FeeCalculationRequest,
    FeeCalculationResult,
    FeeInvoiceCreate,
    FeeInvoiceRead,
    FeeInvoiceStatusUpdate,
)
from app.modules.registry.models import Estate, House, HouseMembership, User, EstateBaseline


async def create_charge(
    db: AsyncSession,
    data: ChargeCreate,
    created_by_user_id: UUID,
) -> Charge:
    # Validate estate
    result = await db.execute(select(Estate).where(Estate.id == data.estate_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Estate not found")

    # Validate house belongs to estate
    result = await db.execute(
        select(House).where(
            House.id == data.house_id,
            House.estate_id == data.estate_id,
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="House not found in this estate")
    # Calculate KRA remitance split (art. 4.1 - KES 50)
    kra = min(Decimal("50.00"), data.amount)
    local = data.amount - kra

    charge = Charge(
        estate_id=data.estate_id,
        house_id=data.house_id,
        amount=data.amount,
        kra_amount=kra,
        local_amount=local,
        description=data.description,
        due_date=data.due_date,
        status=ChargeStatus.PENDING,
        created_by_user_id=created_by_user_id,
    )
    db.add(charge)
    await _adjust_house_balance(db, data.house_id, data.amount)
    await db.commit()
    await db.refresh(charge)
    return charge


async def list_charges(
    db: AsyncSession,
    estate_id: UUID | None = None,
    house_id: UUID | None = None,
    status: ChargeStatus | None = None,
) -> list[Charge]:
    query = select(Charge).order_by(Charge.created_at.desc())
    if estate_id:
        query = query.where(Charge.estate_id == estate_id)
    if house_id:
        query = query.where(Charge.house_id == house_id)
    if status:
        query = query.where(Charge.status == status)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_charge(db: AsyncSession, charge_id: UUID) -> Charge:
    result = await db.execute(select(Charge).where(Charge.id == charge_id))
    charge = result.scalar_one_or_none()
    if not charge:
        raise HTTPException(status_code=404, detail="Charge not found")
    return charge


async def cancel_charge(db: AsyncSession, charge_id: UUID) -> Charge:
    charge = await get_charge(db, charge_id)
    if charge.status == ChargeStatus.PAID:
        raise HTTPException(status_code=400, detail="Cannot cancel a paid charge")
    already_paid = await _paid_total(db, charge.id)
    remaining = charge.amount - already_paid
    if remaining > 0:
        await _adjust_house_balance(db, charge.house_id, -remaining)
    charge.status = ChargeStatus.CANCELLED
    await db.commit()
    db.expire_all()
    return await get_charge(db, charge_id)


async def _paid_total(db: AsyncSession, charge_id: UUID) -> Decimal:
    result = await db.execute(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.charge_id == charge_id
        )
    )
    return result.scalar_one()


async def record_payment(
    db: AsyncSession,
    data: PaymentCreate,
    recorded_by_user_id: UUID,
) -> Payment:
    charge = await get_charge(db, data.charge_id)

    if charge.status in (ChargeStatus.PAID, ChargeStatus.CANCELLED):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot pay a charge with status {charge.status.value}",
        )

    already_paid = await _paid_total(db, charge.id)
    remaining = charge.amount - already_paid

    if data.amount > remaining:
        raise HTTPException(
            status_code=400,
            detail=f"Payment exceeds remaining balance ({remaining})",
        )

    payment = Payment(
        estate_id=charge.estate_id,
        house_id=charge.house_id,
        charge_id=charge.id,
        amount=data.amount,
        method=data.method,
        reference=data.reference,
        recorded_by_user_id=recorded_by_user_id,
    )
    await _adjust_house_balance(db, charge.house_id, -data.amount)
    db.add(payment)

    new_total = already_paid + data.amount
    if new_total >= charge.amount:
        charge.status = ChargeStatus.PAID
    else:
        charge.status = ChargeStatus.PARTIAL

    await db.commit()
    await db.refresh(payment)
    return payment


async def list_payments(
    db: AsyncSession,
    estate_id: UUID | None = None,
    house_id: UUID | None = None,
    charge_id: UUID | None = None,
) -> list[Payment]:
    query = select(Payment).order_by(Payment.created_at.desc())
    if estate_id:
        query = query.where(Payment.estate_id == estate_id)
    if house_id:
        query = query.where(Payment.house_id == house_id)
    if charge_id:
        query = query.where(Payment.charge_id == charge_id)
    result = await db.execute(query)
    return list(result.scalars().all())


async def create_suspense(
    db: AsyncSession,
    data: SuspenseCreate,
    recorded_by_user_id: UUID,
) -> SuspensePayment:
    result = await db.execute(select(Estate).where(Estate.id == data.estate_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Estate not found")

    row = SuspensePayment(
        estate_id=data.estate_id,
        amount=data.amount,
        method=data.method,
        reference=data.reference,
        note=data.note,
        status=SuspenseStatus.UNMATCHED,
        recorded_by_user_id=recorded_by_user_id,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def list_suspense(
    db: AsyncSession,
    estate_id: UUID | None = None,
    status: SuspenseStatus | None = None,
) -> list[SuspensePayment]:
    query = select(SuspensePayment).order_by(SuspensePayment.created_at.desc())
    if estate_id:
        query = query.where(SuspensePayment.estate_id == estate_id)
    if status:
        query = query.where(SuspensePayment.status == status)
    result = await db.execute(query)
    return list(result.scalars().all())


async def allocate_suspense(
    db: AsyncSession,
    suspense_id: UUID,
    data: SuspenseAllocate,
    mapped_by_user_id: UUID,
) -> SuspensePayment:
    # 1. Atomic claim — prevents double allocation
    result = await db.execute(
        update(SuspensePayment)
        .where(
            SuspensePayment.id == suspense_id,
            SuspensePayment.status == SuspenseStatus.UNMATCHED,
        )
        .values(
            status=SuspenseStatus.MANUALLY_MAPPED,
            mapped_by_user_id=mapped_by_user_id,
            mapped_at=datetime.now(timezone.utc),
        )
    )
    if result.rowcount == 0:
        raise HTTPException(
            status_code=400,
            detail="Suspense payment not found or already allocated",
        )

    # 2. Load suspense + charge
    suspense = (
        await db.execute(select(SuspensePayment).where(SuspensePayment.id == suspense_id))
    ).scalar_one()

    charge = await get_charge(db, data.charge_id)

    if charge.estate_id != suspense.estate_id:
        raise HTTPException(status_code=400, detail="Charge is in a different estate")

    if charge.status in (ChargeStatus.PAID, ChargeStatus.CANCELLED):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot allocate to a charge with status {charge.status.value}",
        )

    already_paid = await _paid_total(db, charge.id)
    remaining = charge.amount - already_paid

    if suspense.amount > remaining:
        # roll back the claim
        await db.rollback()
        raise HTTPException(
            status_code=400,
            detail=f"Suspense amount exceeds remaining balance ({remaining})",
        )

    # 3. Create real payment + update charge
    payment = Payment(
        estate_id=charge.estate_id,
        house_id=charge.house_id,
        charge_id=charge.id,
        amount=suspense.amount,
        method=suspense.method,
        reference=suspense.reference,
        recorded_by_user_id=mapped_by_user_id,
    )
    db.add(payment)

    new_total = already_paid + suspense.amount
    charge.status = (
        ChargeStatus.PAID if new_total >= charge.amount else ChargeStatus.PARTIAL
    )

    suspense.mapped_to_house_id = charge.house_id
    suspense.mapped_to_charge_id = charge.id

    await db.commit()
    db.expire_all()
    return (
        await db.execute(select(SuspensePayment).where(SuspensePayment.id == suspense_id))
    ).scalar_one()


def _normalize_phone(phone: str) -> str:
    p = phone.strip().replace(" ", "").replace("+", "")
    if p.startswith("0"):
        p = "254" + p[1:]
    if not p.startswith("254") or len(p) != 12:
        raise HTTPException(status_code=400, detail="Phone must be 2547XXXXXXXX")
    return p


async def initiate_stk(
    db: AsyncSession,
    data: StkPushCreate,
    user_id: UUID,
) -> MpesaStkRequest:
    charge = await get_charge(db, data.charge_id)
    if charge.status in (ChargeStatus.PAID, ChargeStatus.CANCELLED):
        raise HTTPException(status_code=400, detail="Charge is not payable")

    already = await _paid_total(db, charge.id)
    remaining = charge.amount - already
    if remaining <= 0:
        raise HTTPException(status_code=400, detail="Nothing remaining on charge")

    phone = _normalize_phone(data.phone)
    amount_str = str(int(remaining))

    client = MpesaClient()
    try:
        resp = await client.stk_push(
            phone=phone,
            amount=amount_str,
            account_reference=str(charge.id)[:12],
            transaction_desc=charge.description[:20],
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"M-Pesa error: {e}")

    row = MpesaStkRequest(
        estate_id=charge.estate_id,
        house_id=charge.house_id,
        charge_id=charge.id,
        phone=phone,
        amount=remaining,
        checkout_request_id=resp.get("CheckoutRequestID"),
        merchant_request_id=resp.get("MerchantRequestID"),
        status=MpesaRequestStatus.PENDING,
        initiated_by_user_id=user_id,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def handle_mpesa_callback(db: AsyncSession, payload: dict) -> dict:
    body = payload.get("Body", {}).get("stkCallback", {})
    checkout_id = body.get("CheckoutRequestID")
    result_code = str(body.get("ResultCode", ""))
    result_desc = body.get("ResultDesc")

    if not checkout_id:
        return {"ResultCode": 1, "ResultDesc": "Missing CheckoutRequestID"}

    result = await db.execute(
        select(MpesaStkRequest).where(
            MpesaStkRequest.checkout_request_id == checkout_id
        )
    )
    req = result.scalar_one_or_none()
    if not req:
        return {"ResultCode": 0, "ResultDesc": "Accepted"}

    if req.status == MpesaRequestStatus.SUCCESS:
        return {"ResultCode": 0, "ResultDesc": "Already processed"}

    req.raw_callback = payload
    req.result_code = result_code
    req.result_desc = result_desc

    if result_code == "0":
        metadata = {
            i["Name"]: i.get("Value")
            for i in body.get("CallbackMetadata", {}).get("Item", [])
        }
        receipt = metadata.get("MpesaReceiptNumber")
        req.status = MpesaRequestStatus.SUCCESS
        req.mpesa_receipt_number = str(receipt) if receipt else None

        await record_payment(
            db,
            PaymentCreate(
                charge_id=req.charge_id,
                amount=req.amount,
                method=PaymentMethod.MPESA,
                reference=req.mpesa_receipt_number,
            ),
            recorded_by_user_id=req.initiated_by_user_id,
        )
    else:
        req.status = (
            MpesaRequestStatus.CANCELLED
            if result_code == "1032"
            else MpesaRequestStatus.FAILED
        )
        await db.commit()

    return {"ResultCode": 0, "ResultDesc": "Accepted"}


async def mock_stk_success(db: AsyncSession, checkout_request_id: str) -> dict:
    if settings.mpesa_env != "mock":
        raise HTTPException(
            status_code=400, detail="Mock only allowed when MPESA_ENV=mock"
        )

    payload = {
        "Body": {
            "stkCallback": {
                "CheckoutRequestID": checkout_request_id,
                "ResultCode": 0,
                "ResultDesc": "The service request is processed successfully.",
                "CallbackMetadata": {
                    "Item": [
                        {"Name": "Amount", "Value": 0},
                        {
                            "Name": "MpesaReceiptNumber",
                            "Value": f"MOCK{uuid.uuid4().hex[:8].upper()}",
                        },
                        {"Name": "PhoneNumber", "Value": "254700000000"},
                    ]
                },
            }
        }
    }
    return await handle_mpesa_callback(db, payload)


async def list_stk_requests(
    db: AsyncSession,
    estate_id: UUID | None = None,
    charge_id: UUID | None = None,
) -> list[MpesaStkRequest]:
    query = select(MpesaStkRequest).order_by(MpesaStkRequest.created_at.desc())
    if estate_id:
        query = query.where(MpesaStkRequest.estate_id == estate_id)
    if charge_id:
        query = query.where(MpesaStkRequest.charge_id == charge_id)
    result = await db.execute(query)
    return list(result.scalars().all())


async def _adjust_house_balance(
    db: AsyncSession,
    house_id: UUID,
    delta: Decimal, 
) -> Decimal:
    """ ### Locked balance update: SELECT FOR UPDATE, floor at 0."""
    result = await db.execute(
        select(House).where(House.id == house_id).with_for_update()
    )
    house = result.scalar_one_or_none()
    if not house:
        raise HTTPException(status_code=404, detail="House not found")

    new_balance = house.current_balance + delta
    if new_balance < 0:
        new_balance = Decimal("0.00")
    house.current_balance = new_balance
    return new_balance


async def auto_allocate(
    db: AsyncSession,
    data: AutoAllocateCreate,
    recorded_by_user_id: UUID,
) -> AutoAllocateResult:
    # Validate house
    result = await db.execute(select(House).where(House.id == data.house_id))
    house = result.scalar_one_or_none()
    if not house:
        raise HTTPException(status_code=404, detail="House not found")

    # Open charges, oldest first
    result = await db.execute(
        select(Charge)
        .where(
            Charge.house_id == data.house_id,
            Charge.status.in_([ChargeStatus.PENDING, ChargeStatus.PARTIAL]),
        )
        .order_by(Charge.created_at.asc())
    )
    charges = list(result.scalars().all())

    remaining_to_apply = data.amount
    created_payments: list[Payment] = []

    for charge in charges:
        if remaining_to_apply <= 0:
            break

        already_paid = await _paid_total(db, charge.id)
        remaining_on_charge = charge.amount - already_paid
        if remaining_on_charge <= 0:
            continue

        apply = min(remaining_to_apply, remaining_on_charge)

        payment = await record_payment(
            db,
            PaymentCreate(
                charge_id=charge.id,
                amount=apply,
                method=data.method,
                reference=data.reference,
            ),
            recorded_by_user_id=recorded_by_user_id,
        )
        created_payments.append(payment)
        remaining_to_apply -= apply

    suspense_row = None
    if remaining_to_apply > 0:
        from app.modules.financial.schemas import SuspenseCreate

        suspense_row = await create_suspense(
            db,
            SuspenseCreate(
                estate_id=house.estate_id,
                amount=remaining_to_apply,
                method=data.method,
                reference=data.reference,
                note="Auto-allocate remainder",
            ),
            recorded_by_user_id=recorded_by_user_id,
        )

    total_applied = data.amount - remaining_to_apply
    return AutoAllocateResult(
        payments=created_payments,
        suspense=suspense_row,
        total_applied=total_applied,
        remainder=remaining_to_apply,
    )


async def recompute_house_balance(
    db: AsyncSession,
    house_id: UUID,
) -> Decimal:
    result = await db.execute(
        select(House).where(House.id == house_id).with_for_update()
    )
    house = result.scalar_one_or_none()
    if not house:
        raise HTTPException(status_code=404, detail="House not found")

    result = await db.execute(
        select(Charge).where(
            Charge.house_id == house_id,
            Charge.status.in_([ChargeStatus.PENDING, ChargeStatus.PARTIAL]),
        )
    )
    charges = list(result.scalars().all())

    total = Decimal("0.00")
    for charge in charges:
        paid = await _paid_total(db, charge.id)
        remaining = charge.amount - paid
        if remaining > 0:
            total += remaining

    house.current_balance = total
    await db.commit()
    await db.refresh(house)
    return house.current_balance


async def _resolve_recipient(
    db: AsyncSession, house_id: UUID
) -> tuple[User | None, str | None]:
    """Return (user, phone) for the best payable resident on the house."""
    result = await db.execute(
        select(HouseMembership, User)
        .join(User, User.id == HouseMembership.user_id)
        .where(
            HouseMembership.house_id == house_id,
            HouseMembership.moved_out_at.is_(None),
            HouseMembership.can_pay == True,
        )
        .order_by(HouseMembership.is_primary.desc())
    )
    row = result.first()
    if not row:
        return None, None
    membership, user = row
    return user, user.phone


async def run_arrears_reminders(
    db: AsyncSession,
    estate_id: UUID,
    zone_id: UUID | None = None,
) -> ReminderRunResult:
    # Validate estate
    result = await db.execute(select(Estate).where(Estate.id == estate_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Estate not found")

    # Houses in estate (optionally filtered by zone)
    house_q = select(House).where(House.estate_id == estate_id)
    if zone_id:
        house_q = house_q.where(House.zone_id == zone_id)
    houses = (await db.execute(house_q)).scalars().all()

    sent = skipped_vacant = skipped_no_recipient = skipped_no_arrears = 0
    logs: list[ReminderLog] = []

    for house in houses:
        if house.status == HouseStatus.VACANT:
            log = ReminderLog(
                estate_id=estate_id,
                house_id=house.id,
                status="skipped_vacant",
                channel="mock",
            )
            db.add(log)
            logs.append(log)
            skipped_vacant += 1
            continue

        # Open charges
        charge_result = await db.execute(
            select(Charge).where(
                Charge.house_id == house.id,
                Charge.status.in_([ChargeStatus.PENDING, ChargeStatus.PARTIAL]),
            )
        )
        open_charges = charge_result.scalars().all()
        if not open_charges:
            skipped_no_arrears += 1
            continue

        user, phone = await _resolve_recipient(db, house.id)
        if not user or not phone:
            log = ReminderLog(
                estate_id=estate_id,
                house_id=house.id,
                status="skipped_no_recipient",
                channel="mock",
            )
            db.add(log)
            logs.append(log)
            skipped_no_recipient += 1
            continue

        charge_ids_str = ",".join(str(c.id) for c in open_charges)
        total_owed = sum((c.amount for c in open_charges), Decimal("0"))
        preview = (
            f"Reminder: House {house.house_number} has outstanding levy "
            f"KES {total_owed}. Reply or use the link to pay via M-Pesa."
        )

        log = ReminderLog(
            estate_id=estate_id,
            house_id=house.id,
            charge_ids=charge_ids_str,
            recipient_user_id=user.id,
            recipient_phone=phone,
            status="sent",
            channel="mock",
            message_preview=preview,
        )
        db.add(log)
        logs.append(log)
        sent += 1

    await db.commit()
    for log in logs:
        await db.refresh(log)

    return ReminderRunResult(
        total_houses_checked=len(houses),
        sent=sent,
        skipped_vacant=skipped_vacant,
        skipped_no_recipient=skipped_no_recipient,
        skipped_no_arrears=skipped_no_arrears,
        logs=[ReminderLogRead.model_validate(l) for l in logs],
    )


async def resend_stk_for_charge(
    db: AsyncSession,
    charge_id: UUID,
    user_id: UUID,
    phone: str | None = None,
) -> MpesaStkRequest:
    # Lock the charge
    result = await db.execute(
        select(Charge).where(Charge.id == charge_id).with_for_update()
    )
    charge = result.scalar_one_or_none()
    if not charge:
        raise HTTPException(status_code=404, detail="Charge not found")

    if charge.status in (ChargeStatus.PAID, ChargeStatus.CANCELLED):
        raise HTTPException(status_code=400, detail="Charge is not payable")

    # 90-second cooldown
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=90)
    recent = await db.execute(
        select(MpesaStkRequest).where(
            MpesaStkRequest.charge_id == charge_id,
            MpesaStkRequest.created_at >= cutoff,
            MpesaStkRequest.status == MpesaRequestStatus.PENDING,
        )
    )
    if recent.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="An STK push for this charge is already in flight (try again in 90 seconds)",
        )

    # Resolve phone if not supplied
    if not phone:
        user, resolved_phone = await _resolve_recipient(db, charge.house_id)
        if not resolved_phone:
            raise HTTPException(status_code=400, detail="No payable resident phone found")
        phone = resolved_phone

    data = StkPushCreate(charge_id=charge_id, phone=phone)
    return await initiate_stk(db, data, user_id)


async def calculate_fee_against_baseline(
    db: AsyncSession,
    estate_id: UUID,
    collection_amount: Decimal,
) -> FeeCalculationResult:
    # Get active baseline (reuse the function from registry if imported, or query directly)
    result = await db.execute(
        select(EstateBaseline).where(
            EstateBaseline.estate_id == estate_id,
            EstateBaseline.is_active == True,
        )
    )
    baseline = result.scalar_one_or_none()
    if not baseline:
        raise HTTPException(
            status_code=404,
            detail="No active baseline found for this estate. Freeze a baseline first.",
        )

    # Provisional pilot parameters
    SHARE_RATE = Decimal("0.15")   # 15% of uplift
    FLOOR = Decimal("0.00")
    CEILING = None                 # no ceiling for now

    uplift = max(Decimal("0.00"), collection_amount - baseline.baseline_amount)
    raw_fee = (uplift * SHARE_RATE).quantize(Decimal("0.01"))
    fee = max(FLOOR, raw_fee)
    if CEILING is not None:
        fee = min(fee, CEILING)

    return FeeCalculationResult(
        estate_id=estate_id,
        baseline_id=baseline.id,
        baseline_amount=baseline.baseline_amount,
        denominator_count=baseline.denominator_count,
        collection_amount=collection_amount,
        uplift=uplift,
        share_rate=SHARE_RATE,
        calculated_fee=fee,
        floor_applied=FLOOR,
        ceiling_applied=CEILING,
        note=baseline.note,
    )


async def calculate_fee_against_baseline(
        db : AsyncSession,
        estate_id: UUID,
        collection_amount: Decimal,
) -> FeeCalculationResult:
    # Estate + Active baseline
    estate_result = await db.execute(select(Estate).where(Estate.id == estate_id))
    estate = estate_result.scalar_one_or_none()
    if not estate:
        raise HTTPException(status_code=404, detail="Estate not found")

    baseline_result = await db.execute(
        select(EstateBaseline).where(
            EstateBaseline.estate_id == estate_id,
            EstateBaseline.is_active == True,
        )
    )
    baseline = baseline_result.scalar_one_or_none()
    if not baseline:
        raise HTTPException(
            status_code=404,
            detail="No active baseline found for this estate. Freeze a baseline first.",
        )

    # Configurable with pilot defaults
    share_rate = estate.fee_share_rate if estate.fee_share_rate is not None else Decimal("0.15")
    floor = estate.fee_floor if estate.fee_floor is not None else Decimal("0.00")
    ceiling = estate.fee_ceiling # can stay None

    uplift = max(Decimal("0.00"), collection_amount - baseline.baseline_amount)
    raw_fee = (uplift * share_rate).quantize(Decimal("0.01"))
    fee = max(floor, raw_fee)
    if ceiling is not None:
        fee = min(fee, ceiling)

    return FeeCalculationResult(
        estate_id=estate.id,
        baseline_id=baseline.id,
        baseline_amount=baseline.baseline_amount,
        denominator_count=baseline.denominator_count,
        collection_amount=collection_amount,
        uplift=uplift,
        share_rate=share_rate,
        calculated_fee=fee,
        floor_applied=floor,
        ceiling_applied=ceiling,
        note=baseline.note
    )


async def calculate_fee_from_payments(
    db: AsyncSession,
    estate_id: UUID,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
) -> FeeCalculationResult:
    # Sum Payments for the estate (optionally filltered by period)
    query = select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.estate_id == estate_id
    )
    if period_start is not None:
        query = query.where(Payment.paid_at >= period_start)
    if period_end is not None:
        query = query.where(Payment.paid_at <= period_end)

    result = await db.execute(query)
    collection_amount = result.scalar_one()
    # ensure decimal
    collection_amount = Decimal(str(collection_amount))

    return await calculate_fee_against_baseline(db, estate_id, collection_amount)


async def create_fee_invoice(
    db: AsyncSession,
    estate_id: UUID,
    data: FeeInvoiceCreate,
    created_by: UUID | None = None,
) -> FeeInvoice:
    # Re-use the existing calculator
    calc = await calculate_fee_against_baseline(
        db, estate_id, data.collection_amount
    )

    invoice = FeeInvoice(
        estate_id=estate_id,
        baseline_id=calc.baseline_id,
        period_start=data.period_start,
        period_end=data.period_end,
        baseline_amount=calc.baseline_amount,
        collection_amount=calc.collection_amount,
        uplift=calc.uplift,
        share_rate=calc.share_rate,
        calculated_fee=calc.calculated_fee,
        status="draft",
        note=data.note or calc.note,
        created_by=created_by,
    )
    db.add(invoice)
    await db.commit()
    await db.refresh(invoice)
    return invoice


async def list_fee_invoices(
    db: AsyncSession,
    estate_id: UUID,
) -> list[FeeInvoice]:
    result = await db.execute(
        select(FeeInvoice)
        .where(FeeInvoice.estate_id == estate_id)
        .order_by(FeeInvoice.created_at.desc())
    )
    return list(result.scalars().all())


async def update_fee_invoice_status(
    db: AsyncSession,
    invoice_id: UUID,
    new_status: str,
) -> FeeInvoice:
    allowed = {"draft", "issued", "paid", "cancelled"}
    if new_status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Status must be one of {allowed}",
        )

    result = await db.execute(select(FeeInvoice).where(FeeInvoice.id == invoice_id))
    invoice = result.scalar_one_or_none()
    if not invoice:
        raise HTTPException(status_code=404, detail="Fee invoice not found")

    invoice.status = new_status
    await db.commit()
    await db.refresh(invoice)
    return invoice


async def create_fee_invoice_from_payments(
    db: AsyncSession,
    estate_id: UUID,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
    created_by: UUID | None = None,
    note: str | None = None,
) -> FeeInvoice:
    # 1. Sum payments for the period
    query = select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.estate_id == estate_id
    )
    if period_start is not None:
        query = query.where(Payment.paid_at >= period_start)
    if period_end is not None:
        query = query.where(Payment.paid_at <= period_end)

    result = await db.execute(query)
    collection_amount = Decimal(str(result.scalar_one()))

    if collection_amount <= 0:
        raise HTTPException(
            status_code=400,
            detail="No payments found for the given period. Cannot create fee invoice.",
        )

    # 2. Create the invoice using the existing
    data = FeeInvoiceCreate(
        collection_amount=collection_amount,
        period_start=period_start,
        period_end=period_end,
        note=note or "Auto-generate from payments",
    )
    return await create_fee_invoice(db, estate_id, data, created_by=created_by)


async def backfill_kra_split(db: AsyncSession) -> dict:
    """One-off backfill for charges that still hve kra_amount = 0 and local_amount = 0."""
    result = await db.execute(
        select(Charge).where(
            Charge.kra_amount == 0,
            Charge.local_amount == 0,
        )
    )
    charges = result.scalars().all()

    updated = 0
    for charge in charges:
        kra = min(Decimal("50.00"), charge.amount)
        local = charge.amount - kra
        charge.kra_amount = kra
        charge.local_amount = local
        updated += 1

    await db.commit()
    return {"updated": updated, "message": f"Back-filled {updated} charges"}
    