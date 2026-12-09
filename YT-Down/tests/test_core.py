from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
import time
import unittest
from urllib.parse import urlencode
from unittest.mock import patch

from database import Database, parse_datetime, utc_now
from main import Settings
from services.adsterra import sign_unlock, verify_telegram_init_data, verify_unlock
from services.khqrpay import KHQRPayClient


class SecurityHelpersTests(unittest.TestCase):
    def test_telegram_init_data_signature_and_expiry(self) -> None:
        token = "test-bot-token"
        fields = {
            "auth_date": str(int(time.time())),
            "user": json.dumps({"id": 123}, separators=(",", ":")),
        }
        check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
        secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        fields["hash"] = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()

        self.assertEqual(verify_telegram_init_data(urlencode(fields), token)["id"], 123)
        fields["user"] = json.dumps({"id": 456}, separators=(",", ":"))
        with self.assertRaises(ValueError):
            verify_telegram_init_data(urlencode(fields), token)

    def test_unlock_is_signed_and_expires(self) -> None:
        issued_at = int(time.time())
        token = sign_unlock("secret", 123, issued_at, "nonce")
        self.assertTrue(verify_unlock("secret", 123, token))
        self.assertFalse(verify_unlock("other-secret", 123, token))
        self.assertFalse(verify_unlock("secret", 456, token))
        self.assertFalse(verify_unlock("secret", 123, sign_unlock("secret", 123, issued_at - 181, "old")))

    def test_khqr_webhook_uses_raw_body_signature(self) -> None:
        client = KHQRPayClient("", "", "webhook-secret")
        body = b'{"event":"payment.update","id":123}'
        valid = "sha256=" + hmac.new(
            b"webhook-secret", body, hashlib.sha256
        ).hexdigest()

        self.assertTrue(client.verify_webhook(body, valid))
        self.assertFalse(client.verify_webhook(body + b" ", valid))
        self.assertFalse(client.verify_webhook(body, None))


class SettingsTests(unittest.TestCase):
    def test_render_port_takes_precedence_over_local_port(self) -> None:
        with patch.dict(
            os.environ,
            {"PORT": "9123", "WEB_PORT": "8000", "ADSTERRA_DIRECT_LINK": ""},
            clear=True,
        ):
            settings = Settings.from_env()
        self.assertEqual(settings.web_port, 9123)


class DatabaseTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.db = Database(self.path)
        await self.db.initialize()

    async def asyncTearDown(self) -> None:
        for suffix in ("", "-shm", "-wal"):
            try:
                os.remove(self.path + suffix)
            except FileNotFoundError:
                pass

    async def test_skip_and_download_grants_are_single_use(self) -> None:
        user_id = 123
        allowed, _ = await self.db.consume_skip(user_id)
        self.assertTrue(allowed)
        allowed, remaining = await self.db.consume_skip(user_id)
        self.assertFalse(allowed)
        self.assertIsNotNone(remaining)

        url = "https://youtu.be/example"
        await self.db.set_pending_download(user_id, url)
        await self.db.grant_download(user_id, url)
        self.assertEqual(await self.db.consume_download_grant(user_id), url)
        self.assertIsNone(await self.db.consume_download_grant(user_id))

    async def test_paid_transaction_extends_premium_once_and_checks_amount(self) -> None:
        user_id = 456
        await self.db.ensure_user(user_id)
        await self.db.record_payment("payment-1", user_id, 7, "bakong", 0.99)

        self.assertIsNone(await self.db.fulfill_payment("payment-1", 1.00))
        fulfilled = await self.db.fulfill_payment("payment-1", 0.99)
        self.assertIsNotNone(fulfilled)
        expiry = parse_datetime(fulfilled["premium_expiry"])
        self.assertIsNotNone(expiry)
        self.assertGreater((expiry - utc_now()).total_seconds(), 6 * 24 * 60 * 60)
        self.assertIsNone(await self.db.fulfill_payment("payment-1", 0.99))
        self.assertTrue(await self.db.is_premium(user_id))

    async def test_webapp_unlock_nonce_cannot_be_replayed(self) -> None:
        user_id = 789
        await self.db.ensure_user(user_id)
        issued_at = int(time.time())
        await self.db.register_webapp_unlock(user_id, "single-use", issued_at)

        self.assertTrue(await self.db.consume_webapp_unlock(user_id, "single-use", issued_at))
        self.assertFalse(await self.db.consume_webapp_unlock(user_id, "single-use", issued_at))
