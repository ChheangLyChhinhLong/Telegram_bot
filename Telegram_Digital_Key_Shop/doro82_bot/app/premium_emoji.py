import json
import re
from pathlib import Path
from typing import Any

from aiogram import Bot
from aiogram.client.default import Default
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.methods import TelegramMethod
from aiogram.types import (
    InlineKeyboardMarkup,
    MessageEntity,
    ReplyKeyboardMarkup,
)


_MAPPING_PATH = Path(__file__).parent / "constants" / "premium_emojis.json"
_MAPPING_DATA = json.loads(_MAPPING_PATH.read_text(encoding="utf-8"))
if _MAPPING_DATA.get("version") != 1 or not isinstance(
    _MAPPING_DATA.get("emoji_ids"), dict
):
    raise ValueError(f"Invalid Premium emoji mapping file: {_MAPPING_PATH}")

PREMIUM_EMOJI_IDS: dict[str, str] = {}
for _emoji, _emoji_id in _MAPPING_DATA["emoji_ids"].items():
    if not isinstance(_emoji, str) or not _emoji:
        raise ValueError("Premium emoji mapping keys must be non-empty strings")
    if _emoji_id == "":
        continue
    if not isinstance(_emoji_id, str) or not _emoji_id.isdigit():
        raise ValueError(f"Invalid Premium emoji ID for {_emoji!r}")
    PREMIUM_EMOJI_IDS[_emoji] = _emoji_id

_EMOJI_IDS_BY_TEXT: dict[str, str] = {}
for _emoji, _emoji_id in PREMIUM_EMOJI_IDS.items():
    _base_emoji = _emoji.replace("\ufe0f", "")
    _EMOJI_IDS_BY_TEXT[_emoji] = _emoji_id
    _EMOJI_IDS_BY_TEXT[_base_emoji] = _emoji_id
    if len(_base_emoji) == 1:
        _EMOJI_IDS_BY_TEXT[f"{_base_emoji}\ufe0f"] = _emoji_id

_EMOJI_PATTERN = (
    re.compile(
        "|".join(
            re.escape(emoji)
            for emoji in sorted(_EMOJI_IDS_BY_TEXT, key=len, reverse=True)
        )
    )
    if _EMOJI_IDS_BY_TEXT
    else None
)
_HTML_PARTS = re.compile(r"(<[^>]*>)")
_HTML_TAG = re.compile(r"</?([A-Za-z][A-Za-z0-9-]*)")
_SKIP_EMOJI_TAGS = {"code", "pre", "tg-emoji"}


def _replace_emoji_text(text: str) -> str:
    if _EMOJI_PATTERN is None:
        return text

    def replace(match: re.Match[str]) -> str:
        emoji = match.group(0)
        return f'<tg-emoji emoji-id="{_EMOJI_IDS_BY_TEXT[emoji]}">{emoji}</tg-emoji>'

    return _EMOJI_PATTERN.sub(replace, text)


def premium_emoji_html(text: str) -> str:
    if _EMOJI_PATTERN is None:
        return text
    parts = _HTML_PARTS.split(text)
    output: list[str] = []
    skipped_tags: list[str] = []
    for part in parts:
        if part.startswith("<"):
            output.append(part)
            tag = _HTML_TAG.match(part)
            if not tag:
                continue
            tag_name = tag.group(1).lower()
            if tag_name not in _SKIP_EMOJI_TAGS:
                continue
            if part.startswith("</"):
                if skipped_tags and skipped_tags[-1] == tag_name:
                    skipped_tags.pop()
            elif not part.endswith("/>"):
                skipped_tags.append(tag_name)
        elif skipped_tags:
            output.append(part)
        else:
            output.append(_replace_emoji_text(part))
    return "".join(output)


def _utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _emoji_entities(text: str) -> list[MessageEntity]:
    if _EMOJI_PATTERN is None:
        return []
    return [
        MessageEntity(
            type="custom_emoji",
            offset=_utf16_length(text[: match.start()]),
            length=_utf16_length(match.group(0)),
            custom_emoji_id=_EMOJI_IDS_BY_TEXT[match.group(0)],
        )
        for match in _EMOJI_PATTERN.finditer(text)
    ]


def _premium_button(button: Any) -> Any:
    if _EMOJI_PATTERN is None:
        return button
    if button.icon_custom_emoji_id:
        return button
    text = button.text.strip()
    match = _EMOJI_PATTERN.match(text)
    if match:
        label = text[match.end() :].strip()
    else:
        trailing_match = next(
            (
                candidate
                for candidate in _EMOJI_PATTERN.finditer(text)
                if candidate.end() == len(text)
            ),
            None,
        )
        if not trailing_match:
            return button
        match = trailing_match
        label = text[: match.start()].strip()
    return button.model_copy(
        update={
            "text": label or " ",
            "icon_custom_emoji_id": _EMOJI_IDS_BY_TEXT[match.group(0)],
        }
    )


def _premium_markup(markup: Any) -> Any:
    if isinstance(markup, InlineKeyboardMarkup):
        rows = [
            [_premium_button(button) for button in row]
            for row in markup.inline_keyboard
        ]
        return markup.model_copy(update={"inline_keyboard": rows})
    if isinstance(markup, ReplyKeyboardMarkup):
        rows = [
            [_premium_button(button) for button in row]
            for row in markup.keyboard
        ]
        return markup.model_copy(update={"keyboard": rows})
    return markup


def _text_content_updates(target: Any, default_parse_mode: str | None) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    parse_mode = getattr(target, "parse_mode", None)
    if parse_mode == Default("parse_mode"):
        parse_mode = default_parse_mode

    for text_field, entities_field in (
        ("text", "entities"),
        ("caption", "caption_entities"),
    ):
        text = getattr(target, text_field, None)
        if not isinstance(text, str):
            continue
        if parse_mode == "HTML":
            updates[text_field] = premium_emoji_html(text)
        elif parse_mode is None and hasattr(target, entities_field):
            generated_entities = _emoji_entities(text)
            if generated_entities:
                existing_entities = getattr(target, entities_field, None) or []
                updates[entities_field] = [*existing_entities, *generated_entities]
    return updates


def prepare_telegram_method(
    bot: Bot, method: TelegramMethod[Any]
) -> TelegramMethod[Any]:
    updates = _text_content_updates(method, bot.default.parse_mode)

    media = getattr(method, "media", None)
    if isinstance(media, list):
        updated_media = []
        for item in media:
            media_updates = _text_content_updates(item, bot.default.parse_mode)
            updated_media.append(
                item.model_copy(update=media_updates) if media_updates else item
            )
        if updated_media != media:
            updates["media"] = updated_media
    elif media is not None:
        media_updates = _text_content_updates(media, bot.default.parse_mode)
        if media_updates:
            updates["media"] = media.model_copy(update=media_updates)

    markup = getattr(method, "reply_markup", None)
    if markup is not None:
        updates["reply_markup"] = _premium_markup(markup)
    return method.model_copy(update=updates) if updates else method


class PremiumEmojiSession(AiohttpSession):
    async def make_request(
        self,
        bot: Bot,
        method: TelegramMethod[Any],
        timeout: int | None = None,
    ) -> Any:
        return await super().make_request(
            bot,
            prepare_telegram_method(bot, method),
            timeout,
        )
