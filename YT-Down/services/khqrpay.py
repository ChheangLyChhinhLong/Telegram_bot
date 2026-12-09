from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

import httpx


BASE_URL = "https://khqrpay.site"
CREATE_PATHS = {
    "bakong": "/api/v1/bakong/create",
    "aba": "/api/v1/aba/create",
}


class KHQRPayError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


class KHQRPayClient:
    def __init__(self, bakong_key: str, aba_key: str, webhook_secret: str = "") -> None:
        self.keys = {"bakong": bakong_key, "aba": aba_key}
        self.webhook_secret = webhook_secret

    async def create_payment(
        self, gateway: str, amount_usd: float, webhook_url: str | None,
        idempotency_key: str,
    ) -> dict[str, Any]:
        key = self.keys.get(gateway, "")
        if not key:
            raise KHQRPayError("missing_api_key", f"No {gateway} API key is configured.")
        payload: dict[str, Any] = {"amount": amount_usd}
        if webhook_url:
            payload["webhook"] = webhook_url
        headers = {
            "Authorization": f"Bearer {key}",
            "Idempotency-Key": idempotency_key,
            "Content-Type": "application/json",
        }
        return await self._request("POST", CREATE_PATHS[gateway], headers=headers, json=payload)

    async def get_status(self, payment_id: str, gateway: str) -> dict[str, Any]:
        key = self.keys.get(gateway, "")
        if not key:
            raise KHQRPayError("missing_api_key", f"No {gateway} API key is configured.")
        response = await self._request(
            "GET", "/api/v1/payment", headers={"Authorization": f"Bearer {key}"},
            params={"id": payment_id},
        )
        return response.get("payment", response)

    def verify_webhook(self, raw_body: bytes, signature: str | None) -> bool:
        if not self.webhook_secret or not signature:
            return False
        expected = "sha256=" + hmac.new(
            self.webhook_secret.encode(), raw_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    @staticmethod
    def parse_error(status_code: int, body: bytes) -> KHQRPayError:
        try:
            payload = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            payload = {}
        return KHQRPayError(
            str(payload.get("error", f"http_{status_code}")),
            str(payload.get("error_text") or payload.get("msg") or "KHQRPay request failed."),
        )

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=25) as client:
                response = await client.request(method, BASE_URL + path, **kwargs)
        except httpx.HTTPError as exc:
            raise KHQRPayError("network_error", str(exc)) from exc
        if response.status_code >= 400:
            raise self.parse_error(response.status_code, response.content)
        try:
            payload = response.json()
        except ValueError as exc:
            raise KHQRPayError("invalid_response", "KHQRPay returned invalid JSON.") from exc
        if not isinstance(payload, dict) or payload.get("ok") is False:
            raise self.parse_error(response.status_code, response.content)
        return payload
