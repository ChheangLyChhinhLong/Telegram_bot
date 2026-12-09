import asyncio
from unittest.mock import AsyncMock

import pytest

from app import main


def test_lifespan_closes_clients_when_telegram_startup_fails(monkeypatch):
    monkeypatch.setattr(main.settings, "admin_group_id", -1001234567890)
    monkeypatch.setattr(main.settings, "telegram_admin_ids", "123456")
    monkeypatch.setattr(main.settings, "reseller_api_key", "reseller-key")
    monkeypatch.setattr(main.settings, "khpay_webhook_secret", "webhook-secret")
    monkeypatch.setattr(
        main.settings, "khpay_webhook_url", "https://example.com/webhook/khpay"
    )
    monkeypatch.setattr(
        main,
        "acreate_client",
        AsyncMock(return_value=object()),
    )
    monkeypatch.setattr(
        main.bot.session,
        "close",
        AsyncMock(),
    )
    monkeypatch.setattr(main.payments, "close", AsyncMock())
    monkeypatch.setattr(main.reseller, "close", AsyncMock())
    monkeypatch.setattr(
        main.bot,
        "delete_my_commands",
        AsyncMock(side_effect=RuntimeError("Unauthorized")),
    )

    async def run_lifespan():
        with pytest.raises(RuntimeError, match="Unauthorized"):
            async with main.lifespan(main.app):
                pytest.fail("The lifespan should not start with rejected Telegram credentials")

    asyncio.run(run_lifespan())

    main.bot.session.close.assert_awaited_once()
    main.payments.close.assert_awaited_once()
    main.reseller.close.assert_awaited_once()
