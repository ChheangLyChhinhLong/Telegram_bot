from aiogram import Bot
from aiogram.methods import SendMediaGroup, SendMessage, SendPhoto
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from app.premium_emoji import PREMIUM_EMOJI_IDS, prepare_telegram_method


def test_shop_button_premium_emoji_ids_match_the_updated_ids():
    assert {
        "⚙️": PREMIUM_EMOJI_IDS["⚙️"],
        "👤": PREMIUM_EMOJI_IDS["👤"],
        "🛍": PREMIUM_EMOJI_IDS["🛍"],
        "💰": PREMIUM_EMOJI_IDS["💰"],
    } == {
        "⚙️": "6073664281503605670",
        "👤": "5422683699130933153",
        "🛍": "628484773754858337",
        "💰": "6228765605080605101",
    }


def test_premium_emoji_ids_render_in_html_and_reply_keyboard():
    bot = Bot("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    markup = ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="👤 Account"),
                KeyboardButton(text="💰 Add funds"),
            ],
            [KeyboardButton(text="🛍 Digital Products")],
        ]
    )
    method = SendMessage(
        chat_id=1,
        text="<b>👤 Account</b> <code>👤</code>",
        parse_mode="HTML",
        reply_markup=markup,
    )

    prepared = prepare_telegram_method(bot, method)

    assert prepared.text == (
        f'<b><tg-emoji emoji-id="{PREMIUM_EMOJI_IDS["👤"]}">👤</tg-emoji> '
        "Account</b> <code>👤</code>"
    )
    buttons = prepared.reply_markup.keyboard
    assert buttons[0][0].text == "Account"
    assert buttons[0][0].icon_custom_emoji_id == PREMIUM_EMOJI_IDS["👤"]
    assert buttons[0][1].text == "Add funds"
    assert buttons[0][1].icon_custom_emoji_id == PREMIUM_EMOJI_IDS["💰"]
    assert buttons[1][0].text == "Digital Products"
    assert buttons[1][0].icon_custom_emoji_id == PREMIUM_EMOJI_IDS["🛍"]


def test_premium_emoji_ids_render_in_plain_text_entities_and_inline_keyboard():
    bot = Bot("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💳 Pay", callback_data="pay")]
        ]
    )
    method = SendMessage(
        chat_id=1,
        text="💰 Add funds",
        reply_markup=markup,
    )

    prepared = prepare_telegram_method(bot, method)

    assert prepared.text == "💰 Add funds"
    assert [
        (entity.type, entity.offset, entity.length, entity.custom_emoji_id)
        for entity in prepared.entities
    ] == [
        ("custom_emoji", 0, 2, PREMIUM_EMOJI_IDS["💰"]),
    ]
    button = prepared.reply_markup.inline_keyboard[0][0]
    assert button.text == "Pay"
    assert button.icon_custom_emoji_id == PREMIUM_EMOJI_IDS["💳"]


def test_every_configured_premium_emoji_renders_as_a_custom_emoji_entity():
    bot = Bot("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    text = " ".join(PREMIUM_EMOJI_IDS)
    method = SendMessage(chat_id=1, text=text)

    prepared = prepare_telegram_method(bot, method)

    assert [
        entity.custom_emoji_id for entity in prepared.entities
    ] == list(PREMIUM_EMOJI_IDS.values())


def test_premium_emoji_matching_accepts_optional_emoji_presentation_selector():
    bot = Bot("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    method = SendMessage(
        chat_id=1,
        text="🖼️",
        parse_mode="HTML",
    )

    prepared = prepare_telegram_method(bot, method)

    assert prepared.text == (
        f'<tg-emoji emoji-id="{PREMIUM_EMOJI_IDS["🖼"]}">🖼️</tg-emoji>'
    )


def test_emoji_only_inline_buttons_use_premium_custom_emoji_icons():
    bot = Bot("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="➖", callback_data="decrease"),
                InlineKeyboardButton(text="➕", callback_data="increase"),
                InlineKeyboardButton(text="Next ➡️", callback_data="next"),
            ]
        ]
    )
    method = SendMessage(chat_id=1, text="Quantity", reply_markup=markup)

    prepared = prepare_telegram_method(bot, method)
    buttons = prepared.reply_markup.inline_keyboard[0]

    assert [button.text for button in buttons] == [" ", " ", "Next"]
    assert [button.icon_custom_emoji_id for button in buttons] == [
        PREMIUM_EMOJI_IDS["➖"],
        PREMIUM_EMOJI_IDS["➕"],
        PREMIUM_EMOJI_IDS["➡️"],
    ]


def test_premium_emoji_ids_render_in_media_captions_and_albums():
    bot = Bot("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    photo = SendPhoto(
        chat_id=1,
        photo="photo-file-id",
        caption="✅ Paid",
        parse_mode="HTML",
    )
    album = SendMediaGroup(
        chat_id=1,
        media=[InputMediaPhoto(media="photo-file-id", caption="✅ Album")],
    )

    prepared_photo = prepare_telegram_method(bot, photo)
    prepared_album = prepare_telegram_method(bot, album)

    assert prepared_photo.caption == (
        f'<tg-emoji emoji-id="{PREMIUM_EMOJI_IDS["✅"]}">✅</tg-emoji> Paid'
    )
    album_caption = prepared_album.media[0]
    assert album_caption.caption == "✅ Album"
    assert album_caption.caption_entities[0].custom_emoji_id == PREMIUM_EMOJI_IDS[
        "✅"
    ]
