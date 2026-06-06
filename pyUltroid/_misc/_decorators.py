# Ultroid - UserBot
# Copyright (C) 2021-2026 TeamUltroid
#
# This file is a part of < https://github.com/TeamUltroid/Ultroid/ >
# PLease read the GNU Affero General Public License in
# <https://github.com/TeamUltroid/pyUltroid/blob/main/LICENSE>.

import asyncio
import inspect
import re
import sys
from io import BytesIO
from pathlib import Path
from time import gmtime, strftime
from traceback import format_exc

from pyrogram import filters
from pyrogram.errors import (
    FloodWait,
    MessageDeleteForbidden,
    MessageNotModified,
    RPCError,
)
from pyrogram.handlers import MessageHandler

from pyUltroid.exceptions import DependencyMissingError
from strings import get_string

from .. import *
from .. import _ignore_eval
from ..dB import DEVLIST
from ..dB._core import LIST, LOADED
from ..fns.admins import admin_check
from ..fns.helper import bash
from ..fns.helper import time_formatter as tf
from ..version import __version__ as pyver
from ..version import ultroid_version as ult_ver
from . import SUDO_M, owner_and_sudos
from ._wrappers import eod

MANAGER = udB.get_key("MANAGER")
TAKE_EDITS = udB.get_key("TAKE_EDITS")
black_list_chats = set(udB.get_key("BLACKLIST_CHATS") or [])
allow_sudo = SUDO_M.should_allow_sudo


def compile_pattern(data, hndlr):
    if data.startswith("^"):
        data = data[1:]
    if data.startswith("."):
        data = data[1:]
    if hndlr in [" ", "NO_HNDLR"]:
        return re.compile("^" + data, flags=re.S)
    return re.compile("\\" + hndlr + data, flags=re.S)


def _display_name(chat):
    if not chat:
        return "Unknown"
    return (
        getattr(chat, "title", None)
        or " ".join(
            part
            for part in [getattr(chat, "first_name", None), getattr(chat, "last_name", None)]
            if part
        )
        or getattr(chat, "username", None)
        or str(getattr(chat, "id", "Unknown"))
    )


async def _patch_message(client, message, pattern=None, match=None):
    message.client = client
    message.text = message.text or message.caption or ""
    message.chat_id = message.chat.id if message.chat else None
    message.sender_id = message.from_user.id if message.from_user else message.chat_id
    message.sender = message.from_user or message.sender_chat
    message.out = bool(message.from_user and message.from_user.id == client.me.id)
    message.is_private = getattr(message.chat, "type", None) and str(message.chat.type).endswith("PRIVATE")
    message.is_reply = bool(message.reply_to_message_id)
    message.reply_to_msg_id = message.reply_to_message_id
    message.pattern_match = match
    if not getattr(message, "chat", None) and message.chat_id:
        message.chat = await client.get_chat(message.chat_id)

    async def get_reply_message():
        if message.reply_to_message:
            return await _patch_message(client, message.reply_to_message)
        if message.reply_to_message_id:
            reply = await client.get_messages(message.chat_id, message.reply_to_message_id)
            return await _patch_message(client, reply)
        return None

    message.get_reply_message = get_reply_message

    async def get_chat():
        return message.chat or await client.get_chat(message.chat_id)

    async def reply(text=None, file=None, buttons=None, **kwargs):
        return await client.send_message(
            message.chat_id,
            text,
            file=file,
            buttons=buttons,
            reply_to_message_id=message.id,
            **kwargs,
        )

    message.get_chat = get_chat
    message.reply = reply
    return message


def _base_filter(pattern, func):
    async def checker(_, client, message):
        text = message.text or message.caption or ""
        if black_list_chats and message.chat and message.chat.id in black_list_chats:
            return False
        matched = pattern.search(text) if pattern else None
        if pattern and not matched:
            return False
        if callable(func):
            try:
                patched = await _patch_message(client, message, pattern, matched)
                return bool(func(patched))
            except Exception:
                return False
        return True

    return filters.create(checker)


async def _report_crash(event, chat, exc):
    LOGS.exception(exc)
    date = strftime("%Y-%m-%d %H:%M:%S", gmtime())
    ftext = "**Ultroid Client Error**\n\n"
    ftext += f"**Py-Ultroid Version:** `{pyver}`\n"
    ftext += f"**Ultroid Version:** `{ult_ver}`\n"
    ftext += f"**PyroBlack/Pyrogram Runtime**\n"
    ftext += f"**Hosted At:** `{HOSTED_ON}`\n\n"
    ftext += "--------START ULTROID CRASH LOG--------"
    ftext += f"\n**Date:** `{date}`"
    ftext += f"\n**Group:** `{event.chat_id}` {_display_name(chat)}"
    ftext += f"\n**Sender ID:** `{event.sender_id}`"
    ftext += f"\n**Replied:** `{event.is_reply}`"
    ftext += f"\n\n**Event Trigger:**\n`{event.text}`"
    ftext += f"\n\n**Traceback info:**\n`{format_exc()}`"
    ftext += f"\n\n**Error text:**\n`{sys.exc_info()[1]}`"
    ftext += "\n\n--------END ULTROID CRASH LOG--------"
    stdout, stderr = await bash('git log --pretty=format:"%an: %s" -5')
    ftext += f"\n\n**Last 5 commits:**\n`{stdout + (stderr or '')}`"
    log_channel = udB.get_key("LOG_CHANNEL")
    if not log_channel:
        return
    if len(ftext) > 4096:
        with BytesIO(ftext.encode()) as file:
            file.name = "logs.txt"
            await asst.send_document(log_channel, file, caption="Ultroid Client Error")
    else:
        await asst.send_message(log_channel, ftext)


def ultroid_cmd(
    pattern=None, manager=False, ultroid_bot=ultroid_bot, asst=asst, **kwargs
):
    owner_only = kwargs.get("owner_only", False)
    groups_only = kwargs.get("groups_only", False)
    admins_only = kwargs.get("admins_only", False)
    fullsudo = kwargs.get("fullsudo", False)
    only_devs = kwargs.get("only_devs", False)
    func = kwargs.get("func", lambda e: True)

    def decor(dec):
        async def wrapp(client, message):
            cmd_pattern = compile_pattern(pattern, HNDLR) if pattern else None
            match = cmd_pattern.search(message.text or message.caption or "") if cmd_pattern else None
            ult = await _patch_message(client, message, cmd_pattern, match)
            chat = ult.chat
            try:
                if udB.get_key("COMMAND_LOGGER"):
                    command_name = pattern if pattern else ult.text.split()[0].lstrip(HNDLR)
                    chat_name = _display_name(chat)
                    LOGS.info(
                        "Command '%s' executed by user ID %s in chat %s (%s)",
                        command_name,
                        ult.sender_id,
                        ult.chat_id,
                        chat_name,
                    )
                    if log_channel := udB.get_key("LOG_CHANNEL"):
                        await asst.send_message(
                            log_channel,
                            f"Command `{command_name}` executed by `{ult.sender_id}` in `{ult.chat_id}` ({chat_name})",
                        )
                if not ult.out:
                    if owner_only:
                        return
                    if ult.sender_id not in owner_and_sudos():
                        return
                    if ult.sender_id in _ignore_eval:
                        return await eod(ult, get_string("py_d1"))
                    if fullsudo and ult.sender_id not in SUDO_M.fullsudos:
                        return await eod(ult, get_string("py_d2"), time=15)
                if chat and getattr(chat, "title", None):
                    title = chat.title.lower()
                    if "#noub" in title and ult.sender_id not in DEVLIST:
                        return
                if ult.is_private and (groups_only or admins_only):
                    return await eod(ult, get_string("py_d3"))
                if admins_only and not await admin_check(ult):
                    return await eod(ult, get_string("py_d5"))
                if only_devs and not udB.get_key("I_DEV"):
                    return await eod(ult, get_string("py_d4").format(HNDLR), time=10)
                await dec(ult)
            except FloodWait as fwerr:
                seconds = getattr(fwerr, "value", 0)
                if log_channel := udB.get_key("LOG_CHANNEL"):
                    await asst.send_message(
                        log_channel,
                        f"`FloodWaitError: sleeping for {tf((seconds + 10) * 1000)}`",
                    )
                await asyncio.sleep(seconds + 10)
            except (DependencyMissingError, MessageNotModified, MessageDeleteForbidden) as er:
                LOGS.debug(er)
            except RPCError as er:
                return await eod(ult, f"`Telegram error: {er}`")
            except KeyboardInterrupt:
                pass
            except Exception as exc:
                await _report_crash(ult, chat, exc)
                if ult.out:
                    await eod(ult, "`An error occurred. Check logs.`", time=10)

        cmd = compile_pattern(pattern, HNDLR) if pattern else None
        base = _base_filter(cmd, func)
        ultroid_bot.add_handler(MessageHandler(wrapp, base))
        if allow_sudo and HNDLR != SUDO_HNDLR:
            sudo_cmd = compile_pattern(pattern, SUDO_HNDLR) if pattern else None
            ultroid_bot.add_handler(MessageHandler(wrapp, _base_filter(sudo_cmd, func)))
        if manager and MANAGER:
            manager_cmd = compile_pattern(pattern, "/") if pattern else None
            asst.add_handler(MessageHandler(wrapp, _base_filter(manager_cmd, func)))
        if DUAL_MODE and not (manager and DUAL_HNDLR == "/"):
            dual_cmd = compile_pattern(pattern, DUAL_HNDLR) if pattern else None
            asst.add_handler(MessageHandler(wrapp, _base_filter(dual_cmd, func)))

        file = Path(inspect.stack()[1].filename)
        if "addons/" in str(file):
            LOADED.setdefault(file.stem, []).append(wrapp)
        if pattern:
            LIST.setdefault(file.stem, []).append(pattern)
        return wrapp

    return decor
