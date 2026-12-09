from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import qrcode
import uvicorn
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import httpx

from database import Database, parse_datetime, utc_now
from keyboards import (
    ad_gate, admin_menu, formats, gateways, main_menu, payment_actions,
    plans, welcome_inline,
)
from locales import locale_key, tr
from services.adsterra import (
    AdsterraService, sign_unlock, verify_telegram_init_data, verify_unlock,
)
from services.downloader import DownloadError, Downloader
from services.khqrpay import KHQRPayClient, KHQRPayError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("youtube_bot")

PLAN_AMOUNTS = {7: 0.99, 30: 2.49, 90: 5.99, 365: 14.99}
PLAN_LABELS = {7: "7 Days Pass", 30: "1 Month VIP", 90: "3 Months Pro", 365: "1 Year Unlimited"}
VIDEO_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"}
YOUTUBE_URL = re.compile(r"https?://\S+", re.IGNORECASE)


@dataclass(frozen=True)
class Settings:
    bot_token: str
    database_path: str
    public_base_url: str
    web_host: str
    web_port: int
    telegram_api_base_url: str
    upload_limit_bytes: int
    adsterra_api_token: str
    adsterra_direct_link: str
    bakong_api_key: str
    aba_api_key: str
    webhook_secret: str
    admin_user_id: int | None

    @classmethod
    def from_env(cls) -> "Settings":
        local_api = os.getenv("TELEGRAM_API_BASE_URL", "").strip()
        default_mb = 2048 if local_api else 49
        admin_id = os.getenv("ADMIN_USER_ID", "").strip()
        adsterra_direct_link = os.getenv("ADSTERRA_DIRECT_LINK", "").strip()
        if adsterra_direct_link:
            parsed_ad_link = urlparse(adsterra_direct_link)
            if parsed_ad_link.scheme != "https" or not parsed_ad_link.hostname:
                raise ValueError("ADSTERRA_DIRECT_LINK must be an HTTPS URL")
        return cls(
            bot_token=os.getenv("BOT_TOKEN", "").strip(),
            database_path=os.getenv("DATABASE_PATH", "bot.sqlite3"),
            public_base_url=os.getenv("PUBLIC_BASE_URL", "").rstrip("/"),
            web_host=os.getenv("WEB_HOST", "0.0.0.0"),
            web_port=int(os.getenv("PORT", os.getenv("WEB_PORT", "8000"))),
            telegram_api_base_url=local_api,
            upload_limit_bytes=int(os.getenv("TELEGRAM_UPLOAD_LIMIT_MB", str(default_mb))) * 1024 * 1024,
            adsterra_api_token=os.getenv("ADSTERRA_API_TOKEN", "").strip(),
            adsterra_direct_link=adsterra_direct_link,
            bakong_api_key=os.getenv("KHQR_BAKONG_API_KEY", "").strip(),
            aba_api_key=os.getenv("KHQR_ABA_API_KEY", "").strip(),
            webhook_secret=os.getenv("KHQR_WEBHOOK_SECRET", "").strip(),
            admin_user_id=int(admin_id) if admin_id.isdigit() else None,
        )


class AdStart(BaseModel):
    init_data: str


class AdComplete(BaseModel):
    init_data: str
    session: str


def valid_youtube_url(text: str) -> str | None:
    for candidate in YOUTUBE_URL.findall(text):
        candidate = candidate.rstrip(".,!?)]}")
        parsed = urlparse(candidate)
        if parsed.scheme == "https" and (parsed.hostname or "").lower() in VIDEO_HOSTS:
            if parsed.path and parsed.path != "/":
                return candidate
    return None


def create_app(
    settings: Settings,
    bot: Bot,
    db: Database,
    adsterra: AdsterraService,
    khqrpay: KHQRPayClient,
) -> FastAPI:
    app = FastAPI(title="YouTube Downloader Bot Webhooks", docs_url=None, redoc_url=None)

    async def finish_ad(user_id: int, session: str) -> str:
        if not adsterra.complete_session(session, user_id):
            raise HTTPException(status_code=400, detail="Invalid or incomplete ad session")
        pending_url = await db.get_pending_download(user_id)
        if not pending_url:
            raise HTTPException(status_code=409, detail="No pending download")
        issued_at = int(time.time())
        unlock_token = sign_unlock(settings.bot_token, user_id, issued_at, session)
        if not verify_unlock(settings.bot_token, user_id, unlock_token):
            raise HTTPException(status_code=401, detail="Invalid unlock token")
        await db.grant_download(user_id, pending_url)
        await db.register_webapp_unlock(user_id, session, issued_at)
        return unlock_token

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/miniapp", response_class=HTMLResponse)
    async def miniapp() -> HTMLResponse:
        return HTMLResponse(adsterra.html())

    @app.post("/ad/start")
    async def ad_start(payload: AdStart) -> dict[str, str]:
        try:
            user = verify_telegram_init_data(payload.init_data, settings.bot_token)
            user_id = int(user["id"])
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(status_code=401, detail="Invalid Telegram WebApp data") from exc
        if not adsterra.direct_link:
            raise HTTPException(status_code=503, detail="Ad link is not configured")
        return {"session": adsterra.new_session(user_id)}

    @app.post("/ad/complete")
    async def ad_complete(payload: AdComplete) -> dict[str, str]:
        try:
            user = verify_telegram_init_data(payload.init_data, settings.bot_token)
            user_id = int(user["id"])
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(status_code=401, detail="Invalid Telegram WebApp data") from exc
        token = await finish_ad(user_id, payload.session)
        return {"token": token}

    @app.post("/webhooks")
    async def payment_webhook(request: Request) -> dict[str, str]:
        raw_body = await request.body()
        signature = request.headers.get("X-Webhook-Signature")
        if not khqrpay.verify_webhook(raw_body, signature):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
        try:
            payload = json.loads(raw_body)
            payment_id = str(payload["id"])
            status = str(payload["status"])
            amount = float(payload["amount"])
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Invalid webhook payload") from exc
        txn = await db.get_transaction(payment_id)
        if not txn:
            raise HTTPException(status_code=404, detail="Unknown payment")
        if (
            payload.get("event") != "payment.update"
            or payload.get("type") != txn["gateway"]
            or status not in {"Paid", "Expired", "Failed"}
        ):
            raise HTTPException(status_code=400, detail="Unsupported payment update")
        if status == "Paid":
            fulfilled = await db.fulfill_payment(payment_id, amount)
            if fulfilled:
                await notify_payment(bot, db, fulfilled)
            elif txn["status"] != "Paid" or abs(float(txn["amount_usd"]) - amount) > 0.001:
                raise HTTPException(status_code=400, detail="Payment amount/status mismatch")
        elif status in {"Expired", "Failed"}:
            await db.update_transaction_status(payment_id, status)
        return {"status": "ok"}

    return app


async def notify_payment(bot: Bot, db: Database, txn: dict) -> None:
    user_id = int(txn["user_id"])
    user = await db.ensure_user(user_id)
    expiry = parse_datetime(txn["premium_expiry"])
    if txn.get("invoice_chat_id") and txn.get("invoice_message_id"):
        try:
            await bot.delete_message(txn["invoice_chat_id"], txn["invoice_message_id"])
        except TelegramAPIError:
            logger.info("Could not remove paid invoice message %s", txn["payment_id"], exc_info=True)
    try:
        await bot.send_message(
            user_id,
            tr(
                user["language"], "payment_success",
                plan=PLAN_LABELS[int(txn["plan_days"])],
                amount=f"{float(txn['amount_usd']):.2f}",
                expiry=expiry.strftime("%Y-%m-%d %H:%M UTC") if expiry else "—",
            ),
        )
    except TelegramAPIError:
        logger.exception("Could not send payment confirmation for %s", txn["payment_id"])


async def run_bot() -> None:
    load_dotenv()
    settings = Settings.from_env()
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN is required. Copy .env.example to .env and configure it.")
    db = Database(settings.database_path)
    await db.initialize()
    adsterra = AdsterraService(settings.adsterra_api_token, settings.adsterra_direct_link)
    khqrpay = KHQRPayClient(
        settings.bakong_api_key, settings.aba_api_key, settings.webhook_secret
    )
    downloader = Downloader(settings.upload_limit_bytes)
    session = None
    if settings.telegram_api_base_url:
        api = TelegramAPIServer.from_base(settings.telegram_api_base_url, is_local=True)
        session = AiohttpSession(api=api)
    bot = Bot(token=settings.bot_token, session=session) if session else Bot(token=settings.bot_token)
    dispatcher = Dispatcher()
    router = Router()
    dispatcher.include_router(router)
    app = create_app(settings, bot, db, adsterra, khqrpay)

    async def language_for(user_id: int) -> str:
        return (await db.ensure_user(user_id))["language"]

    async def show_formats(user_id: int, message: Message) -> None:
        language = await language_for(user_id)
        url = await db.get_pending_download(user_id)
        if not url:
            await message.answer(tr(language, "send_link"))
            return
        await db.grant_download(user_id, url)
        await message.answer(tr(language, "formats"), reply_markup=formats(language))

    @router.message(F.web_app_data)
    async def webapp_callback(message: Message) -> None:
        if not message.from_user or not message.web_app_data:
            return
        user_id = message.from_user.id
        language = await language_for(user_id)
        try:
            payload = json.loads(message.web_app_data.data)
            if not isinstance(payload, dict) or payload.get("type") != "ad_complete":
                raise ValueError("Unsupported WebApp callback")
            token = str(payload["token"])
            if not verify_unlock(settings.bot_token, user_id, token):
                raise ValueError("Invalid WebApp callback signature")
            issued_text, nonce, _ = token.split(".", 2)
            issued_at = int(issued_text)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            await message.answer(tr(language, "ad_invalid"))
            return
        if not await db.consume_webapp_unlock(user_id, nonce, issued_at):
            await message.answer(tr(language, "ad_invalid"))
            return
        if not await db.get_pending_download(user_id):
            await message.answer(tr(language, "ad_invalid"))
            return
        await message.answer(
            tr(language, "ad_completed") + "\n" + tr(language, "formats"),
            reply_markup=formats(language),
        )

    @router.message(CommandStart())
    async def start(message: Message) -> None:
        user = await db.ensure_user(message.from_user.id)
        markup = admin_menu() if settings.admin_user_id == message.from_user.id else None
        await message.answer(
            tr(user["language"], "welcome"),
            reply_markup=welcome_inline(user["language"]),
            parse_mode="HTML",
        )
        await message.answer(tr(user["language"], "menu_ready"), reply_markup=main_menu(user["language"]))
        if markup:
            await message.answer(tr(user["language"], "admin_stats"), reply_markup=markup)

    @router.message()
    async def incoming_message(message: Message) -> None:
        if not message.from_user or not message.text:
            return
        user_id = message.from_user.id
        user = await db.ensure_user(user_id)
        language = user["language"]
        if message.text in {locale_key("en", "download"), locale_key("km", "download")}:
            await message.answer(tr(language, "send_link"))
            return
        if message.text in {locale_key("en", "buy"), locale_key("km", "buy")}:
            await message.answer(tr(language, "choose_plan"), reply_markup=plans(language))
            return
        if message.text in {locale_key("en", "howto"), locale_key("km", "howto")}:
            await message.answer(tr(language, "howto_text"), parse_mode="HTML")
            return
        if message.text in {locale_key("en", "language"), locale_key("km", "language")}:
            new_language = "km" if language == "en" else "en"
            await db.set_language(user_id, new_language)
            await message.answer(tr(new_language, "welcome"), reply_markup=welcome_inline(new_language), parse_mode="HTML")
            await message.answer("　", reply_markup=main_menu(new_language))
            return
        if message.text in {locale_key("en", "account"), locale_key("km", "account")}:
            expiry = parse_datetime(user["premium_expiry"])
            premium = expiry is not None and expiry > utc_now()
            last_skip = parse_datetime(user["last_skip_at"])
            if last_skip and utc_now() - last_skip < timedelta(hours=24):
                remaining = timedelta(hours=24) - (utc_now() - last_skip)
                quota = tr(language, "skip_wait", hours=int(remaining.total_seconds() // 3600), minutes=int((remaining.total_seconds() % 3600) // 60))
            else:
                quota = tr(language, "skip_available")
            await message.answer(tr(
                language, "account_info",
                status=tr(language, "active") if premium else tr(language, "not_active"),
                expiry=expiry.strftime("%Y-%m-%d %H:%M UTC") if premium and expiry else "—",
                quota=quota,
            ))
            return
        url = valid_youtube_url(message.text)
        if not url:
            return
        await db.set_pending_download(user_id, url)
        if await db.is_premium(user_id):
            await show_formats(user_id, message)
            return
        if not settings.adsterra_direct_link:
            await message.answer(tr(language, "ad_missing"))
        await message.answer(
            tr(language, "ad_gate"),
            reply_markup=ad_gate(language, f"{settings.public_base_url}/miniapp" if settings.public_base_url else None),
        )

    @router.callback_query(F.data == "menu:premium")
    async def premium_menu(callback: CallbackQuery) -> None:
        language = await language_for(callback.from_user.id)
        await callback.answer()
        if callback.message:
            await callback.message.answer(tr(language, "choose_plan"), reply_markup=plans(language))

    @router.callback_query(F.data == "menu:howto")
    async def howto_menu(callback: CallbackQuery) -> None:
        language = await language_for(callback.from_user.id)
        await callback.answer()
        if callback.message:
            await callback.message.answer(tr(language, "howto_text"), parse_mode="HTML")

    @router.callback_query(F.data == "menu:language")
    async def language_menu(callback: CallbackQuery) -> None:
        old = await language_for(callback.from_user.id)
        language = "km" if old == "en" else "en"
        await db.set_language(callback.from_user.id, language)
        await callback.answer()
        if callback.message:
            await callback.message.answer(tr(language, "welcome"), reply_markup=welcome_inline(language), parse_mode="HTML")
            await callback.message.answer(tr(language, "menu_ready"), reply_markup=main_menu(language))

    @router.callback_query(F.data == "ad:missing")
    async def missing_ad(callback: CallbackQuery) -> None:
        language = await language_for(callback.from_user.id)
        await callback.answer(tr(language, "ad_missing"), show_alert=True)

    @router.callback_query(F.data == "download:skip")
    async def skip_ad(callback: CallbackQuery) -> None:
        language = await language_for(callback.from_user.id)
        url = await db.get_pending_download(callback.from_user.id)
        if not url:
            await callback.answer()
            if callback.message:
                await callback.message.answer(tr(language, "send_link"))
            return
        allowed, _ = await db.consume_skip(callback.from_user.id)
        if not allowed:
            await callback.answer(tr(language, "quota_used"), show_alert=True)
            return
        await callback.answer()
        await db.grant_download(callback.from_user.id, url)
        if callback.message:
            await callback.message.answer(tr(language, "formats"), reply_markup=formats(language))

    @router.callback_query(F.data.startswith("plan:"))
    async def choose_plan(callback: CallbackQuery) -> None:
        language = await language_for(callback.from_user.id)
        try:
            days = int((callback.data or "").split(":")[1])
        except (IndexError, ValueError):
            await callback.answer(tr(language, "generic_error"), show_alert=True)
            return
        if days not in PLAN_AMOUNTS:
            await callback.answer(tr(language, "generic_error"), show_alert=True)
            return
        await callback.answer()
        if callback.message:
            await callback.message.answer(tr(language, "choose_gateway"), reply_markup=gateways(language, days))

    @router.callback_query(F.data.startswith("pay:"))
    async def create_payment(callback: CallbackQuery) -> None:
        language = await language_for(callback.from_user.id)
        try:
            _, days_text, gateway = (callback.data or "").split(":")
            days = int(days_text)
            amount = PLAN_AMOUNTS[days]
            if gateway not in {"bakong", "aba"}:
                raise ValueError
        except (ValueError, KeyError):
            await callback.answer(tr(language, "generic_error"), show_alert=True)
            return
        await callback.answer()
        if not callback.message:
            return
        if not settings.public_base_url and settings.webhook_secret:
            await callback.message.answer(tr(language, "payment_unavailable"))
            return
        webhook_url = f"{settings.public_base_url}/webhooks" if settings.public_base_url and settings.webhook_secret else None
        try:
            payment = await khqrpay.create_payment(
                gateway, amount, webhook_url, f"tg{callback.from_user.id}-{time.time_ns()}"
            )
            payment_id = str(payment["id"])
            await db.record_payment(payment_id, callback.from_user.id, days, gateway, amount)
            qr_text = payment.get("qr")
            if not qr_text:
                raise KHQRPayError("missing_qr", "KHQRPay response did not include QR data.")
            image = qrcode.make(qr_text)
            buffer = BytesIO()
            image.save(buffer, format="PNG")
            sent = await callback.message.answer_photo(
                BufferedInputFile(buffer.getvalue(), filename=f"khqr-{payment_id}.png"),
                caption=tr(language, "payment_created", plan=PLAN_LABELS[days]),
                reply_markup=payment_actions(language, payment_id),
            )
            await db.set_invoice_message(payment_id, sent.chat.id, sent.message_id)
        except (KHQRPayError, KeyError, TypeError) as exc:
            logger.warning("KHQR payment creation failed: %s", exc)
            await callback.message.answer(tr(language, "payment_failed", error=str(exc)))

    @router.callback_query(F.data.startswith("status:"))
    async def check_payment(callback: CallbackQuery) -> None:
        language = await language_for(callback.from_user.id)
        payment_id = (callback.data or "").split(":", 1)[1]
        txn = await db.get_transaction(payment_id)
        if not txn or int(txn["user_id"]) != callback.from_user.id:
            await callback.answer(tr(language, "payment_unknown"), show_alert=True)
            return
        await callback.answer()
        if txn["status"] == "Paid":
            user = await db.ensure_user(callback.from_user.id)
            expiry = parse_datetime(user["premium_expiry"])
            if callback.message:
                await callback.message.answer(tr(
                    language, "payment_success",
                    plan=PLAN_LABELS[int(txn["plan_days"])],
                    amount=f"{float(txn['amount_usd']):.2f}",
                    expiry=expiry.strftime("%Y-%m-%d %H:%M UTC") if expiry else "—",
                ))
            return
        try:
            status = await khqrpay.get_status(payment_id, txn["gateway"])
        except KHQRPayError as exc:
            if callback.message:
                await callback.message.answer(tr(language, "payment_failed", error=str(exc)))
            return
        current = str(status.get("status", "Pending"))
        if current == "Paid":
            try:
                amount = float(status["amount"])
            except (KeyError, TypeError, ValueError):
                if callback.message:
                    await callback.message.answer(tr(language, "payment_failed_status"))
                return
            fulfilled = await db.fulfill_payment(payment_id, amount)
            if fulfilled:
                await notify_payment(bot, db, fulfilled)
            else:
                updated_txn = await db.get_transaction(payment_id)
                if not updated_txn or updated_txn["status"] != "Paid":
                    if callback.message:
                        await callback.message.answer(tr(language, "payment_failed_status"))
                    return
            return
        if current in {"Expired", "Failed"}:
            await db.update_transaction_status(payment_id, current)
        if callback.message:
            text = tr(language, "payment_expired") if current == "Expired" else (
                tr(language, "payment_failed_status") if current == "Failed" else tr(language, "payment_pending")
            )
            await callback.message.answer(text)

    @router.callback_query(F.data.startswith("cancel:"))
    async def cancel_payment(callback: CallbackQuery) -> None:
        language = await language_for(callback.from_user.id)
        payment_id = (callback.data or "").split(":", 1)[1]
        txn = await db.get_transaction(payment_id)
        if not txn or int(txn["user_id"]) != callback.from_user.id:
            await callback.answer(tr(language, "payment_unknown"), show_alert=True)
            return
        await callback.answer(tr(language, "cancelled"))
        if callback.message:
            try:
                await callback.message.delete()
            except TelegramAPIError:
                logger.info("Could not delete cancelled invoice %s", payment_id, exc_info=True)

    @router.callback_query(F.data.startswith("format:"))
    async def select_format(callback: CallbackQuery) -> None:
        language = await language_for(callback.from_user.id)
        quality = (callback.data or "").split(":", 1)[1]
        if quality not in {"1080", "720", "360", "mp3"}:
            await callback.answer(tr(language, "generic_error"), show_alert=True)
            return
        user_id = callback.from_user.id
        url = await db.consume_download_grant(user_id)
        if not url:
            if await db.is_premium(user_id):
                url = await db.get_pending_download(user_id)
            if not url:
                await callback.answer(tr(language, "ad_gate"), show_alert=True)
                return
        await callback.answer()
        if not callback.message:
            return
        status_message = await callback.message.answer(tr(language, "download_start"))
        loop = asyncio.get_running_loop()
        progress_value: list[int | None] = [None]

        def progress(percent: float) -> None:
            loop.call_soon_threadsafe(progress_value.__setitem__, 0, int(percent))

        async def animate_status() -> None:
            frames = ("◐", "◓", "◑", "◒")
            frame_index = 0
            last_typing_action = 0.0
            while True:
                now = time.monotonic()
                if now - last_typing_action >= 4:
                    try:
                        await bot.send_chat_action(
                            callback.message.chat.id, action=ChatAction.TYPING
                        )
                    except TelegramAPIError:
                        logger.debug("Could not send typing action", exc_info=True)
                    last_typing_action = now

                percent = progress_value[0]
                if percent is None:
                    text = tr(language, "download_start") + " " + frames[frame_index]
                else:
                    filled = min(10, max(0, percent // 10))
                    bar = "█" * filled + "░" * (10 - filled)
                    text = tr(language, "download_progress", percent=percent, bar=bar) + " " + frames[frame_index]
                try:
                    await status_message.edit_text(text)
                except TelegramAPIError:
                    logger.debug("Could not update download animation", exc_info=True)
                    return

                frame_index = (frame_index + 1) % len(frames)
                await asyncio.sleep(1.5)

        file_path: Path | None = None
        animation_task = asyncio.create_task(animate_status())
        try:
            file_path = await downloader.download(url, quality, progress)
            if quality == "mp3":
                await callback.message.answer_audio(FSInputFile(file_path))
            elif file_path.suffix.lower() == ".mp4":
                await callback.message.answer_video(FSInputFile(file_path), supports_streaming=True)
            else:
                await callback.message.answer_document(FSInputFile(file_path))
            animation_task.cancel()
            try:
                await animation_task
            except asyncio.CancelledError:
                pass
            await status_message.delete()
        except (DownloadError, OSError) as exc:
            logger.warning("Download failed for user %s: %s", user_id, exc)
            await status_message.edit_text(tr(language, "download_failed"))
        finally:
            if not animation_task.done():
                animation_task.cancel()
                try:
                    await animation_task
                except asyncio.CancelledError:
                    pass
            if file_path:
                downloader.cleanup(file_path)

    @router.callback_query(F.data == "admin:stats")
    async def admin_stats(callback: CallbackQuery) -> None:
        language = await language_for(callback.from_user.id)
        if settings.admin_user_id != callback.from_user.id:
            await callback.answer(tr(language, "premium_only"), show_alert=True)
            return
        await callback.answer()
        try:
            stats = await adsterra.get_stats()
            text = json.dumps(stats, ensure_ascii=False)[:3500]
            await callback.message.answer(text)
        except (httpx.HTTPError, RuntimeError, ValueError):
            logger.exception("Could not retrieve Adsterra stats")
            if callback.message:
                await callback.message.answer(tr(language, "stats_unavailable"))

    try:
        await bot.delete_my_commands()
        server = uvicorn.Server(uvicorn.Config(
            app, host=settings.web_host, port=settings.web_port, log_level="info"
        ))
        await asyncio.gather(dispatcher.start_polling(bot), server.serve())
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(run_bot())
