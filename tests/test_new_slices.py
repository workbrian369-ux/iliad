"""
High-value regression tests for the slices added in Nov 2026.
Run with:  pytest tests/test_new_slices.py -v
"""

from decimal import Decimal
from uuid import uuid4

import pytest
from httpx import AsyncClient


# ---------------------------------------------------------------------------
# These fixtures assume you already have a working conftest.py that provides:
#   - client: AsyncClient
#   - admin_headers: dict with Authorization
#   - estate_id: UUID of the test estate
#   - house_id: UUID of a house in that estate
#   - open_charge_id: UUID of a pending charge (optional)
# Adjust the fixture names if yours are different.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_kra_split_on_new_charge(client: AsyncClient, admin_headers, estate_id, house_id):
    """New charges must store kra_amount=50 and local_amount=450 for a 500 levy."""
    payload = {
        "estate_id": str(estate_id),
        "house_id": str(house_id),
        "amount": "500.00",
        "description": "pytest security levy",
    }
    r = await client.post("/financial/charges", json=payload, headers=admin_headers)
    assert r.status_code == 201
    data = r.json()
    assert Decimal(data["kra_amount"]) == Decimal("50.00")
    assert Decimal(data["local_amount"]) == Decimal("450.00")


@pytest.mark.asyncio
async def test_fee_calculation_positive_uplift(client: AsyncClient, admin_headers, estate_id):
    """Collection above baseline must produce a positive fee."""
    payload = {"collection_amount": "90000.00"}
    r = await client.post(
        f"/financial/estates/{estate_id}/fee-calculation",
        json=payload,
        headers=admin_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert Decimal(data["uplift"]) > 0
    assert Decimal(data["calculated_fee"]) > 0


@pytest.mark.asyncio
async def test_fee_calculation_zero_uplift(client: AsyncClient, admin_headers, estate_id):
    """Collection below baseline must produce zero fee."""
    payload = {"collection_amount": "10000.00"}
    r = await client.post(
        f"/financial/estates/{estate_id}/fee-calculation",
        json=payload,
        headers=admin_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert Decimal(data["uplift"]) == Decimal("0.00")
    assert Decimal(data["calculated_fee"]) == Decimal("0.00")


@pytest.mark.asyncio
async def test_closed_incident_is_immutable(client: AsyncClient, admin_headers, closed_incident_id):
    """Once closed_at is set, status changes must be rejected."""
    r = await client.patch(
        f"/incident/incidents/{closed_incident_id}/status",
        json={"status": "resolved"},
        headers=admin_headers,
    )
    assert r.status_code == 400
    assert "immutable" in r.json()["detail"].lower() or "closed" in r.json()["detail"].lower()


@pytest.mark.asyncio
async def test_guard_double_checkin_blocked(client: AsyncClient, admin_headers, estate_id):
    """A guard cannot open a second shift without checking out."""
    # First check-in
    r1 = await client.post(
        "/alerts/shifts/check-in",
        json={"estate_id": str(estate_id)},
        headers=admin_headers,
    )
    # May already be checked in from previous runs – both 201 and 400 are acceptable here
    assert r1.status_code in (201, 400)

    # Second check-in must fail
    r2 = await client.post(
        "/alerts/shifts/check-in",
        json={"estate_id": str(estate_id)},
        headers=admin_headers,
    )
    assert r2.status_code == 400
    assert "already" in r2.json()["detail"].lower() or "open shift" in r2.json()["detail"].lower()