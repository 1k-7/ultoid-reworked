# Ultroid - UserBot
# Copyright (C) 2021-2026 TeamUltroid
#
# This file is a part of < https://github.com/TeamUltroid/Ultroid/ >
# PLease read the GNU Affero General Public License in
# <https://github.com/TeamUltroid/pyUltroid/blob/main/LICENSE>.

import asyncio
import contextlib
import inspect
import os
import time
from logging import Logger
from pathlib import Path

from pyrogram import Client
from pyrogram.errors import (
    AccessTokenExpired,
    AccessTokenInvalid,
    ApiIdInvalid,
    AuthKeyDuplicated,
)
from pyrogram.handlers import CallbackQueryHandler, ChatMemberUpdatedHandler, MessageHandler, RawUpdateHandler
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from ..configs import Var
try:
    from . import LOGS
except ImportError:
    from logging import getLogger

    LOGS = getLogger("pyUltroid")


class Button:
    """Small button factory matching the old plugin-facing API."""

    @staticmethod
    def inline(text, data=None):
        return InlineKeyboardButton(text, callback_data=str(data or text))

    @staticmethod
    def url(text, url=None):
        return InlineKeyboardButton(text, url=url)

    @staticmethod
    def switch_inline(text, query="", same_peer=False):
        return InlineKeyboardButton(
            text,
            switch_inline_query_current_chat=query if same_peer else None,
            switch_inline_query=query if not same_peer else None,
        )

    @staticmethod
    def mention(text, user):
        user_id = getattr(user, "id", user)
        return InlineKeyboardButton(text, user_id=user_id)


def normalise_markup(buttons):
    if not buttons:
        return None
    if isinstance(buttons, InlineKeyboardMarkup):
        return buttons
    if isinstance(buttons, InlineKeyboardButton):
        return InlineKeyboardMarkup([[buttons]])
    if isinstance(buttons, list):
        rows = []
        for row in buttons:
            if isinstance(row, InlineKeyboardButton):
                rows.append([row])
            else:
                rows.append(row)
        return InlineKeyboardMarkup(rows)
    return buttons


class UltroidClient(Client):
    def __init__(
        self,
        session,
        api_id=None,
        api_hash=None,
        bot_token=None,
        udB=None,
        logger: Logger = LOGS,
        log_attempt=True,
        exit_on_error=True,
        *args,
        **kwargs,
    ):
        self._cache = {}
        self._dialogs = []
        self._handle_error = exit_on_error
        self._log_at = log_attempt
        self.logger = logger
        self.udB = udB
        self._bot_token = bot_token
        self._handlers_seen = set()
        workdir = kwargs.pop("workdir", "resources/session")
        os.makedirs(workdir, exist_ok=True)
        session_string = kwargs.pop("session_string", None)
        name = "ultroid"
        if session and isinstance(session, str):
            if session.endswith(".session"):
                name = Path(session).stem
            elif len(session) > 120:
                session_string = session
            else:
                name = session
        if bot_token:
            name = str(session or "asst")
        super().__init__(
            name=name,
            api_id=api_id or Var.API_ID,
            api_hash=api_hash or Var.API_HASH,
            bot_token=bot_token,
            session_string=session_string,
            in_memory=bool(session_string),
            workdir=workdir,
            sleep_threshold=kwargs.pop("sleep_threshold", 60),
            app_version=kwargs.pop("app_version", None),
            device_model=kwargs.pop("device_model", None),
            *args,
            **kwargs,
        )
        self.run_in_loop(self.start_client())

    def __repr__(self):
        return f"<Ultroid.PyroBlackClient self={self.full_name} bot={self._bot}>"

    @property
    def __dict__(self):
        return self.me.__dict__ if self.me else {}

    async def start_client(self):
        if self._log_at:
            self.logger.info("Trying to login with PyroBlack.")
        try:
            await self.start()
        except ApiIdInvalid:
            self.logger.critical("API ID and API_HASH combination does not match!")
            raise SystemExit
        except (AuthKeyDuplicated, EOFError):
            self.logger.critical("Session string expired. Create a new PyroBlack session.")
            if self._handle_error:
                raise SystemExit
        except (AccessTokenExpired, AccessTokenInvalid):
            if self.udB:
                self.udB.del_key("BOT_TOKEN")
            self.logger.critical("Bot token is expired or invalid.")
            raise SystemExit
        self.me = await self.get_me()
        self._bot = bool(getattr(self.me, "is_bot", False))
        if self._log_at:
            self.logger.info("Logged in as %s", self.full_name)

    async def fast_uploader(self, file, **kwargs):
        start = time.time()
        return file, time.time() - start

    async def fast_downloader(self, file, **kwargs):
        start = time.time()
        filename = kwargs.get("filename") or getattr(file, "file_name", None)
        downloaded = await self.download_media(file, file_name=filename)
        return downloaded, time.time() - start

    def run_in_loop(self, function):
        loop = asyncio.get_event_loop()
        return loop.run_until_complete(function)

    def run(self):
        self.run_in_loop(self.idle())

    async def idle(self):
        from pyrogram import idle

        await idle()

    def add_handler(self, func, *args, **kwargs):
        marker = (id(func), repr(args), repr(kwargs))
        if marker in self._handlers_seen:
            return
        self._handlers_seen.add(marker)
        if args and hasattr(args[0], "callback"):
            return super().add_handler(args[0])
        group = kwargs.pop("group", 0)
        return super().add_handler(MessageHandler(func, *args, **kwargs), group=group)

    def add_event_handler(self, func, handler=None, *args, **kwargs):
        if handler is None:
            handler = MessageHandler(func, *args, **kwargs)
        return super().add_handler(handler)

    def on(self, handler, *args, **kwargs):
        def decorator(func):
            self.add_event_handler(func, handler)
            return func

        return decorator

    @property
    def full_name(self):
        first = getattr(self.me, "first_name", "") or ""
        last = getattr(self.me, "last_name", "") or ""
        return (first + " " + last).strip() or getattr(self.me, "username", "Unknown")

    @property
    def uid(self):
        return self.me.id

    def to_dict(self):
        return dict(inspect.getmembers(self))

    async def parse_id(self, text):
        with contextlib.suppress(ValueError, TypeError):
            return int(text)
        chat = await self.get_chat(text)
        return chat.id

    async def get_entity(self, peer):
        with contextlib.suppress(Exception):
            return await self.get_chat(peer)
        return await self.get_users(peer)

    async def get_messages(self, chat_id, message_ids=None, *args, **kwargs):
        limit = kwargs.pop("limit", None)
        if limit is not None:
            messages = []
            async for message in self.get_chat_history(chat_id, limit=limit):
                messages.append(message)
            return messages
        if message_ids is None and args:
            message_ids = args[0]
        return await super().get_messages(chat_id, message_ids, **kwargs)

    async def send_read_acknowledge(self, chat_id, *args, **kwargs):
        return await self.read_chat_history(chat_id)

    async def inline_query(self, bot, query, *args, **kwargs):
        results = await self.get_inline_bot_results(bot, query)
        client = self

        class InlineResult:
            def __init__(self, result):
                self.result = result

            async def click(self, chat_id, reply_to=None, hide_via=True, **click_kwargs):
                return await client.send_inline_bot_result(
                    chat_id,
                    results.query_id,
                    self.result.id,
                    reply_to_message_id=reply_to,
                    hide_via=hide_via,
                )

        return [InlineResult(result) for result in results.results]

    async def iter_messages(self, chat_id, limit=None, reverse=False, **kwargs):
        offset_id = kwargs.pop("offset_id", 0)
        search = kwargs.pop("search", None)
        messages = []
        async for message in self.get_chat_history(
            chat_id, limit=limit or 0, offset_id=offset_id
        ):
            if search and search not in (message.text or message.caption or ""):
                continue
            if reverse:
                messages.append(message)
            else:
                yield message
        if reverse:
            for message in reversed(messages):
                yield message

    async def iter_participants(self, chat_id, **kwargs):
        async for member in self.get_chat_members(chat_id):
            yield member.user

    async def send_message(self, chat_id, text=None, file=None, buttons=None, **kwargs):
        reply_markup = normalise_markup(kwargs.pop("reply_markup", None) or buttons)
        reply_to = kwargs.pop("reply_to", None) or kwargs.pop("reply_to_message_id", None)
        link_preview = kwargs.pop("link_preview", None)
        if file:
            caption = text or kwargs.pop("caption", None)
            return await self.send_document(
                chat_id,
                file,
                caption=caption,
                reply_to_message_id=getattr(reply_to, "id", reply_to),
                reply_markup=reply_markup,
            )
        return await super().send_message(
            chat_id,
            text or "",
            disable_web_page_preview=not bool(link_preview),
            reply_to_message_id=getattr(reply_to, "id", reply_to),
            reply_markup=reply_markup,
            **kwargs,
        )

    async def send_file(self, chat_id, file, caption=None, buttons=None, **kwargs):
        return await self.send_document(
            chat_id,
            file,
            caption=caption or kwargs.pop("text", None),
            reply_to_message_id=kwargs.pop("reply_to", None),
            reply_markup=normalise_markup(buttons),
        )

    async def edit_message(self, chat_id, message_id=None, text=None, buttons=None, **kwargs):
        if message_id is None and hasattr(chat_id, "chat"):
            msg = chat_id
            chat_id, message_id = msg.chat.id, msg.id
        return await super().edit_message_text(
            chat_id,
            message_id,
            text or kwargs.pop("message", ""),
            disable_web_page_preview=not bool(kwargs.pop("link_preview", False)),
            reply_markup=normalise_markup(buttons or kwargs.pop("reply_markup", None)),
        )

    async def upload_file(self, file, *args, **kwargs):
        return file

    async def delete_messages(self, chat_id, message_ids, *args, **kwargs):
        return await super().delete_messages(chat_id, message_ids, revoke=True)


__all__ = [
    "Button",
    "CallbackQueryHandler",
    "ChatMemberUpdatedHandler",
    "MessageHandler",
    "RawUpdateHandler",
    "UltroidClient",
    "normalise_markup",
]
