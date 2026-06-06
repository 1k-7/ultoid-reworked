# Ultroid - UserBot
# Copyright (C) 2021-2026 TeamUltroid
#
# This file is a part of < https://github.com/TeamUltroid/Ultroid/ >
# PLease read the GNU Affero General Public License in
# <https://github.com/TeamUltroid/pyUltroid/blob/main/LICENSE>.

import inspect
import re
from traceback import format_exc

from pyrogram import filters
from pyrogram.errors import QueryIdInvalid
from pyrogram.handlers import CallbackQueryHandler, InlineQueryHandler, MessageHandler
from pyrogram.types import (
    InlineQueryResultArticle,
    InputTextMessageContent,
)

from pyUltroid.startup.BaseClient import Button, normalise_markup

from .. import LOGS, asst, udB, ultroid_bot
from ..fns.admins import admin_check
from . import append_or_update, owner_and_sudos

OWNER = ultroid_bot.full_name

MSG = f"""
**Ultroid - UserBot**
--------------------
**Owner**: [{OWNER}](tg://user?id={ultroid_bot.uid})
**Support**: @TeamUltroid
--------------------
"""

IN_BTTS = [
    [
        Button.url("Repository", url="https://github.com/TeamUltroid/Ultroid"),
        Button.url("Support", url="https://t.me/UltroidSupportChat"),
    ]
]


def _sender_id(event):
    return getattr(getattr(event, "from_user", None), "id", None) or getattr(
        event, "sender_id", None
    )


def asst_cmd(pattern=None, load=None, owner=False, **kwargs):
    """Decorator for assistant commands."""

    name = inspect.stack()[1].filename.split("/")[-1].replace(".py", "")
    regex = re.compile(f"^/{pattern}") if pattern else None

    def ult(func):
        async def handler(client, message):
            message.client = client
            message.sender_id = _sender_id(message)
            message.chat_id = message.chat.id if message.chat else None
            if regex and not regex.search(message.text or message.caption or ""):
                return
            if owner and message.sender_id not in owner_and_sudos():
                return
            try:
                await func(message)
            except Exception as er:
                LOGS.exception(er)

        asst.add_handler(MessageHandler(handler, filters.text | filters.caption))
        if load is not None:
            append_or_update(load, func, name, kwargs)

    return ult


def callback(data=None, from_users=[], admins=False, owner=False, **kwargs):
    """Assistant callback decorator."""

    if "me" in from_users:
        from_users.remove("me")
        from_users.append(ultroid_bot.uid)
    data_re = re.compile(data) if isinstance(data, str) else data

    def ultr(func):
        async def wrapper(client, event):
            event.client = client
            event.sender_id = _sender_id(event)
            event.chat_id = event.message.chat.id if event.message else None
            if data_re:
                payload = event.data or ""
                if isinstance(payload, bytes):
                    payload = payload.decode(errors="ignore")
                if not data_re.search(payload):
                    return
            if admins and not await admin_check(event):
                return
            if from_users and event.sender_id not in from_users:
                return await event.answer("Not for You!", show_alert=True)
            if owner and event.sender_id not in owner_and_sudos():
                return await event.answer(f"This is {OWNER}'s bot!!", show_alert=True)
            try:
                await func(event)
            except Exception as er:
                LOGS.exception(er)

        asst.add_handler(CallbackQueryHandler(wrapper, **kwargs))

    return ultr


def in_pattern(pattern=None, owner=False, **kwargs):
    """Assistant inline decorator."""

    regex = re.compile(pattern) if pattern else None

    def don(func):
        async def wrapper(client, event):
            event.client = client
            event.sender_id = _sender_id(event)
            if regex and not regex.search(event.query or ""):
                return
            if owner and event.sender_id not in owner_and_sudos():
                res = [
                    InlineQueryResultArticle(
                        title="Ultroid Userbot",
                        description="(c) TeamUltroid",
                        input_message_content=InputTextMessageContent(MSG),
                        reply_markup=normalise_markup(IN_BTTS),
                    )
                ]
                return await event.answer(
                    res,
                    switch_pm_text=f"Assistant of {OWNER}",
                    switch_pm_parameter="start",
                )
            try:
                await func(event)
            except QueryIdInvalid:
                pass
            except Exception as er:
                err = format_exc()

                def error_text():
                    return (
                        f"**#ERROR #INLINE**\n\nQuery: `{asst.me.username} {pattern}`"
                        f"\n\n**Traceback:**\n`{format_exc()}`"
                    )

                LOGS.exception(er)
                try:
                    await event.answer(
                        [
                            InlineQueryResultArticle(
                                title="Unhandled Exception has Occured!",
                                input_message_content=InputTextMessageContent(error_text()),
                                reply_markup=normalise_markup(
                                    Button.url("Report", "https://t.me/UltroidSupportChat")
                                ),
                            )
                        ]
                    )
                except QueryIdInvalid:
                    LOGS.exception(err)
                except Exception as er:
                    LOGS.exception(er)
                    await asst.send_message(udB.get_key("LOG_CHANNEL"), error_text())

        asst.add_handler(InlineQueryHandler(wrapper, **kwargs))

    return don
