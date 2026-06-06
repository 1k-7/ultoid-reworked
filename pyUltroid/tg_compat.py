# Ultroid - UserBot
# Copyright (C) 2021-2026 TeamUltroid
#
# PyroBlack compatibility surface for migrated legacy plugins.

import inspect
from types import SimpleNamespace

from pyrogram import errors, filters, raw
from pyrogram.errors import RPCError
from pyrogram.types import InlineKeyboardButton, InputMediaAudio, InputMediaPhoto, InputMediaVideo

from .startup.BaseClient import Button


events = filters
functions = raw.functions
types = raw.types
custom = SimpleNamespace(Button=Button)
LAYER = getattr(raw.all, "layer", 0) if hasattr(raw, "all") else 0
tlobjects = {}


class CompatRequest:
    """Named raw/request placeholder used while plugins are being made native."""

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


def _request_factory(name):
    return type(name, (CompatRequest,), {})


def _error_factory(name):
    pyro_name = name[:-5] if name.endswith("Error") else name
    return getattr(errors, pyro_name, getattr(errors, name, RPCError))


def get_display_name(entity):
    return (
        getattr(entity, "title", None)
        or " ".join(
            part
            for part in [getattr(entity, "first_name", None), getattr(entity, "last_name", None)]
            if part
        )
        or getattr(entity, "username", None)
        or str(getattr(entity, "id", ""))
    ).strip()


def get_peer_id(entity):
    return getattr(entity, "id", entity)


def pack_bot_file_id(file):
    return getattr(file, "file_id", file)


def resolve_bot_file_id(file_id):
    return file_id


def get_input_document(document):
    return document


def get_input_peer(peer):
    return peer


class InputWebDocument:
    def __init__(self, url, size=0, mime_type=None, attributes=None):
        self.url = url
        self.size = size
        self.mime_type = mime_type
        self.attributes = attributes or []


class TextWithEntities:
    def __init__(self, text="", entities=None):
        self.text = text
        self.entities = entities or []


class PollAnswer:
    def __init__(self, text="", option=b""):
        self.text = text
        self.option = option


class Poll:
    def __init__(self, id=0, question="", answers=None, **kwargs):
        self.id = id
        self.question = question
        self.answers = answers or []
        self.kwargs = kwargs


class InputMediaPoll:
    def __init__(self, poll=None, **kwargs):
        self.poll = poll
        self.kwargs = kwargs


class DocumentAttributeAudio:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


class DocumentAttributeVideo:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


class ChatBannedRights:
    def __init__(self, until_date=None, **kwargs):
        self.until_date = until_date
        for key, value in kwargs.items():
            setattr(self, key, value)


class ChatAdminRights:
    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)


class Dialog:
    pass


class Message:
    pass


class MessageMediaDocument:
    pass


class MessageMediaWebPage:
    pass


class User:
    pass


class Channel:
    pass


class Chat:
    pass


class UserFull:
    pass


class InputPeerSelf:
    pass


class InputUserSelf:
    pass


class InputPrivacyValueAllowAll:
    pass


class InputStickerSetItem:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


class InputStickerSetShortName:
    def __init__(self, short_name):
        self.short_name = short_name


class ChannelParticipantAdmin:
    pass


class ChannelParticipantCreator:
    pass


class UserStatusOffline:
    pass


class UserStatusOnline:
    pass


class UserStatusRecently:
    pass


class UserStatusLastMonth:
    pass


class UserStatusLastWeek:
    pass


class UserStatusEmpty:
    pass


class ChannelParticipantsKicked:
    pass


InputMessagesFilterPinned = _request_factory("InputMessagesFilterPinned")
InputMessagesFilterPhotos = _request_factory("InputMessagesFilterPhotos")
InputMessagesFilterDocument = _request_factory("InputMessagesFilterDocument")


def __getattr__(name):
    if name in {"NewMessage", "Raw", "CallbackQuery", "InlineQuery", "ChatAction"}:
        return getattr(filters, "all")
    if name.endswith("Error") or name in {
        "FloodWait",
        "MessageNotModified",
        "MessageDeleteForbidden",
        "ChatAdminRequired",
        "UserNotParticipant",
    }:
        return _error_factory(name)
    if name.startswith(("Input", "Get", "Edit", "Create", "Delete", "Update", "Upload", "Add", "Invite", "Leave", "Join", "Block", "Unblock", "Report", "Set", "Send", "Discard")):
        return _request_factory(name)
    raise AttributeError(name)


__all__ = [name for name, value in globals().items() if not name.startswith("_")]
