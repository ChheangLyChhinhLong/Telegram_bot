from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from locales import locale_key


def main_menu(language: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=locale_key(language, "download")), KeyboardButton(text=locale_key(language, "buy"))],
            [KeyboardButton(text=locale_key(language, "howto")), KeyboardButton(text=locale_key(language, "language"))],
            [KeyboardButton(text=locale_key(language, "account"))],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def welcome_inline(language: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=locale_key(language, "upgrade"), callback_data="menu:premium")],
        [InlineKeyboardButton(text=locale_key(language, "howto_inline"), callback_data="menu:howto")],
        [InlineKeyboardButton(text=locale_key(language, "language_inline"), callback_data="menu:language")],
    ])


def ad_gate(language: str, webapp_url: str | None) -> InlineKeyboardMarkup:
    watch = (
        InlineKeyboardButton(text=locale_key(language, "watch_ad"), web_app=WebAppInfo(url=webapp_url))
        if webapp_url else
        InlineKeyboardButton(text=locale_key(language, "watch_ad"), callback_data="ad:missing")
    )
    return InlineKeyboardMarkup(inline_keyboard=[
        [watch],
        [InlineKeyboardButton(text=locale_key(language, "buy"), callback_data="menu:premium")],
        [InlineKeyboardButton(text=locale_key(language, "skip"), callback_data="download:skip")],
    ])


def formats(language: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=locale_key(language, "q1080"), callback_data="format:1080")],
        [InlineKeyboardButton(text=locale_key(language, "q720"), callback_data="format:720")],
        [InlineKeyboardButton(text=locale_key(language, "q360"), callback_data="format:360")],
        [InlineKeyboardButton(text=locale_key(language, "mp3"), callback_data="format:mp3")],
    ])


def plans(language: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=locale_key(language, "plan_7"), callback_data="plan:7")],
        [InlineKeyboardButton(text=locale_key(language, "plan_30"), callback_data="plan:30")],
        [InlineKeyboardButton(text=locale_key(language, "plan_90"), callback_data="plan:90")],
        [InlineKeyboardButton(text=locale_key(language, "plan_365"), callback_data="plan:365")],
    ])


def gateways(language: str, plan_days: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=locale_key(language, "bakong"), callback_data=f"pay:{plan_days}:bakong")],
        [InlineKeyboardButton(text=locale_key(language, "aba"), callback_data=f"pay:{plan_days}:aba")],
    ])


def payment_actions(language: str, payment_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=locale_key(language, "check_status"), callback_data=f"status:{payment_id}")],
        [InlineKeyboardButton(text=locale_key(language, "cancel"), callback_data=f"cancel:{payment_id}")],
    ])


def admin_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Ad stats", callback_data="admin:stats")]
    ])
