import base64
import uuid
from datetime import datetime

import httpx

from app.core.config import settings


class MpesaClient:
    def __init__(self) -> None:
        self.env = settings.mpesa_env
        if self.env == "production":
            self.base = "https://api.safaricom.co.ke"
        else:
            self.base = "https://sandbox.safaricom.co.ke"

    async def get_access_token(self) -> str:
        if self.env == "mock":
            return "mock-token"
        url = f"{self.base}/oauth/v1/generate?grant_type=client_credentials"
        auth = (settings.mpesa_consumer_key, settings.mpesa_consumer_secret)
        async with httpx.AsyncClient() as client:
            r = await client.get(url, auth=auth, timeout=30)
            r.raise_for_status()
            return r.json()["access_token"]

    def _password(self, timestamp: str) -> str:
        raw = f"{settings.mpesa_shortcode}{settings.mpesa_passkey}{timestamp}"
        return base64.b64encode(raw.encode()).decode()

    async def stk_push(
        self,
        phone: str,
        amount: str,
        account_reference: str,
        transaction_desc: str,
    ) -> dict:
        if self.env == "mock":
            return {
                "MerchantRequestID": f"mr_{uuid.uuid4().hex[:12]}",
                "CheckoutRequestID": f"ws_CO_{uuid.uuid4().hex[:16]}",
                "ResponseCode": "0",
                "ResponseDescription": "Success. Request accepted for processing",
                "CustomerMessage": "Success. Request accepted for processing",
            }

        token = await self.get_access_token()
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        payload = {
            "BusinessShortCode": settings.mpesa_shortcode,
            "Password": self._password(timestamp),
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": amount,
            "PartyA": phone,
            "PartyB": settings.mpesa_shortcode,
            "PhoneNumber": phone,
            "CallBackURL": settings.mpesa_callback_url,
            "AccountReference": account_reference[:12],
            "TransactionDesc": transaction_desc[:20],
        }
        headers = {"Authorization": f"Bearer {token}"}
        url = f"{self.base}/mpesa/stkpush/v1/processrequest"
        async with httpx.AsyncClient() as client:
            r = await client.post(url, json=payload, headers=headers, timeout=30)
            r.raise_for_status()
            return r.json()