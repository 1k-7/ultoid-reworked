# Ultroid - UserBot
# Copyright (C) 2021-2026 TeamUltroid
#
# This file is a part of < https://github.com/TeamUltroid/Ultroid/ >
# PLease read the GNU Affero General Public License in
# <https://github.com/TeamUltroid/pyUltroid/blob/main/LICENSE>.

from asyncio import sleep
from contextlib import suppress

from pyrogram.errors import MessageDeleteForbidden, MessageNotModified
from pyrogram.types import Message

from pyUltroid.startup.BaseClient import normalise_markup


async def eor(event, text=None, time=None, link_preview=False, edit_time=None, **kwargs):
    reply_to = getattr(event, "reply_to_msg_id", None) or getattr(event, "id", None)
    buttons = kwargs.pop("buttons", None)
    reply_markup = normalise_markup(kwargs.pop("reply_markup", None) or buttons)
    file = kwargs.pop("file", None)
    if getattr(event, "out", False) and not file:
        if edit_time:
            await sleep(edit_time)
        with suppress(MessageNotModified):
            ok = await event.edit_text(
                text or "",
                disable_web_page_preview=not bool(link_preview),
                reply_markup=reply_markup,
                **kwargs,
            )
            if time:
                await sleep(time)
                with suppress(Exception):
                    await ok.delete()
            return ok
        ok = event
    else:
        if file:
            ok = await event.client.send_document(
                event.chat_id,
                file,
                caption=text,
                reply_to_message_id=reply_to,
                reply_markup=reply_markup,
            )
        else:
            ok = await event.client.send_message(
                event.chat_id,
                text or "",
                reply_to_message_id=reply_to,
                disable_web_page_preview=not bool(link_preview),
                reply_markup=reply_markup,
                **kwargs,
            )
    if time:
        await sleep(time)
        with suppress(Exception):
            await ok.delete()
    return ok


async def eod(event, text=None, **kwargs):
    kwargs["time"] = kwargs.get("time", 8)
    return await eor(event, text, **kwargs)


async def _try_delete(event):
    try:
        return await event.delete()
    except MessageDeleteForbidden:
        return None
    except Exception as er:
        from . import LOGS

        LOGS.error("Error while deleting message.")
        LOGS.exception(er)
        return None


setattr(Message, "eor", eor)
setattr(Message, "try_delete", _try_delete)
