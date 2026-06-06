# Ultroid - UserBot
# Copyright (C) 2021-2026 TeamUltroid
#
# This file is a part of < https://github.com/TeamUltroid/Ultroid/ >
# PLease read the GNU Affero General Public License in
# <https://www.github.com/TeamUltroid/Ultroid/blob/main/LICENSE/>.

"""PyroBlack-powered chat operations.

Available Commands:
  `{i}cloner <source> <target> [--types text,photo,video] [--exclude gif] [--start id] [--stop id] [--dry]`
  `{i}cleanchat [chat] [--types text,photo,video] [--start id] [--stop id] [--dry] [--yes]`
  `{i}msgscan [chat] [--start id] [--stop id]`
"""

import asyncio
import random
import shlex
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Set, Tuple

from pyrogram import errors, raw

from . import HNDLR, LOGS, ultroid_cmd


KNOWN_TYPES = {
    "text",
    "photo",
    "pic",
    "image",
    "video",
    "gif",
    "animation",
    "sticker",
    "audio",
    "voice",
    "video_note",
    "document",
    "file",
    "poll",
    "contact",
    "location",
    "venue",
    "web_page",
    "service",
    "empty",
}

TYPE_ALIASES = {
    "pics": "photo",
    "pic": "photo",
    "images": "photo",
    "image": "photo",
    "videos": "video",
    "gifs": "gif",
    "animation": "gif",
    "animations": "gif",
    "files": "document",
    "file": "document",
    "docs": "document",
    "doc": "document",
    "texts": "text",
    "stickers": "sticker",
    "audios": "audio",
    "voices": "voice",
    "notes": "video_note",
    "vn": "video_note",
    "polls": "poll",
    "contacts": "contact",
    "locations": "location",
    "venues": "venue",
    "links": "web_page",
    "webpage": "web_page",
    "services": "service",
}


@dataclass
class ParsedArgs:
    positionals: List[str] = field(default_factory=list)
    types: Set[str] = field(default_factory=set)
    exclude: Set[str] = field(default_factory=set)
    start: Optional[int] = None
    stop: Optional[int] = None
    limit: Optional[int] = None
    dry: bool = False
    yes: bool = False
    topics: bool = True


def _normalise_type(value: str) -> str:
    lowered = value.strip().lower().replace("-", "_")
    return TYPE_ALIASES.get(lowered, lowered)


def _parse_type_list(value: str) -> Set[str]:
    parsed = {_normalise_type(part) for part in value.replace("|", ",").split(",")}
    return {item for item in parsed if item and item in KNOWN_TYPES}


def _parse_args(text: str) -> ParsedArgs:
    args = ParsedArgs()
    tokens = shlex.split(text or "")
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in {"--dry", "-n"}:
            args.dry = True
        elif token == "--yes":
            args.yes = True
        elif token == "--no-topics":
            args.topics = False
        elif token.startswith("--types="):
            args.types |= _parse_type_list(token.split("=", 1)[1])
        elif token in {"--types", "-t"} and index + 1 < len(tokens):
            index += 1
            args.types |= _parse_type_list(tokens[index])
        elif token.startswith("--exclude="):
            args.exclude |= _parse_type_list(token.split("=", 1)[1])
        elif token in {"--exclude", "-x"} and index + 1 < len(tokens):
            index += 1
            args.exclude |= _parse_type_list(tokens[index])
        elif token.startswith("--start="):
            args.start = _to_int(token.split("=", 1)[1])
        elif token == "--start" and index + 1 < len(tokens):
            index += 1
            args.start = _to_int(tokens[index])
        elif token.startswith("--stop="):
            args.stop = _to_int(token.split("=", 1)[1])
        elif token == "--stop" and index + 1 < len(tokens):
            index += 1
            args.stop = _to_int(tokens[index])
        elif token.startswith("--limit="):
            args.limit = _to_int(token.split("=", 1)[1])
        elif token == "--limit" and index + 1 < len(tokens):
            index += 1
            args.limit = _to_int(tokens[index])
        else:
            args.positionals.append(token)
        index += 1
    if args.start and args.stop and args.start > args.stop:
        args.start, args.stop = args.stop, args.start
    return args


def _to_int(value: str) -> Optional[int]:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _message_type(message) -> str:
    if getattr(message, "service", None):
        return "service"
    if getattr(message, "empty", None):
        return "empty"
    if getattr(message, "animation", None):
        return "gif"
    checks = (
        ("photo", "photo"),
        ("video", "video"),
        ("sticker", "sticker"),
        ("audio", "audio"),
        ("voice", "voice"),
        ("video_note", "video_note"),
        ("document", "document"),
        ("poll", "poll"),
        ("contact", "contact"),
        ("location", "location"),
        ("venue", "venue"),
        ("web_page", "web_page"),
    )
    for attr, name in checks:
        if getattr(message, attr, None):
            return name
    if getattr(message, "text", None) or getattr(message, "caption", None):
        return "text"
    return "empty"


def _allowed(message, include: Set[str], exclude: Set[str]) -> bool:
    msg_type = _message_type(message)
    if include and msg_type not in include:
        return False
    return msg_type not in exclude


async def _iter_filtered_history(app, chat_id, args: ParsedArgs):
    offset_id = 0
    seen = 0
    while True:
        scanned = 0
        reached_start = False
        chunk = []
        async for message in app.get_chat_history(chat_id, limit=100, offset_id=offset_id):
            scanned += 1
            offset_id = message.id
            if args.stop and message.id > args.stop:
                continue
            if args.start and message.id < args.start:
                reached_start = True
                break
            if _allowed(message, args.types, args.exclude):
                chunk.append(message)
            if args.limit and len(chunk) + seen >= args.limit:
                break
        for message in reversed(chunk):
            yield message
            seen += 1
            if args.limit and seen >= args.limit:
                return
        if reached_start or scanned < 100:
            return


async def _collect_message_ids(app, chat_id, args: ParsedArgs) -> Tuple[List[int], Counter]:
    ids: List[int] = []
    counts: Counter = Counter()
    async for message in _iter_filtered_history(app, chat_id, args):
        ids.append(message.id)
        counts[_message_type(message)] += 1
    ids.sort()
    return ids, counts


def _thread_id(message) -> Optional[int]:
    return (
        getattr(message, "message_thread_id", None)
        or getattr(message, "reply_to_top_message_id", None)
        or getattr(getattr(message, "reply_to_message", None), "message_thread_id", None)
    )


async def _topic_title(app, chat_id, thread_id: int) -> Optional[str]:
    if not thread_id:
        return None
    try:
        starter = await app.get_messages(chat_id, thread_id)
    except Exception:
        return None
    return (
        getattr(starter, "forum_topic_created", None)
        and getattr(starter.forum_topic_created, "title", None)
    ) or getattr(starter, "text", None)


async def _list_topics_raw(app, chat_id) -> Dict[str, int]:
    if raw is None:
        return {}
    topics: Dict[str, int] = {}
    try:
        peer = await app.resolve_peer(chat_id)
    except Exception:
        return topics
    offset_date = 0
    offset_id = 0
    offset_topic = 0
    while True:
        try:
            result = await app.invoke(
                raw.functions.channels.GetForumTopics(
                    channel=peer,
                    q="",
                    offset_date=offset_date,
                    offset_id=offset_id,
                    offset_topic=offset_topic,
                    limit=100,
                )
            )
        except Exception:
            return topics
        batch = getattr(result, "topics", []) or []
        for topic in batch:
            title = getattr(topic, "title", None)
            topic_id = getattr(topic, "id", None) or getattr(topic, "top_message", None)
            if title and topic_id:
                topics.setdefault(title, topic_id)
        if len(batch) < 100:
            return topics
        last = batch[-1]
        offset_topic = getattr(last, "id", 0) or 0
        offset_id = getattr(last, "top_message", 0) or 0
        date = getattr(last, "date", None)
        offset_date = int(date.timestamp()) if hasattr(date, "timestamp") else 0


async def _ensure_topic(app, target_chat, title: str) -> Optional[int]:
    if not title:
        return None
    current = await _list_topics_raw(app, target_chat)
    if title in current:
        return current[title]
    creator = getattr(app, "create_forum_topic", None)
    if creator:
        try:
            topic = await creator(target_chat, title)
            return getattr(topic, "id", None) or getattr(topic, "message_thread_id", None)
        except Exception as exc:
            LOGS.debug("High-level topic creation failed: %s", exc)
    if raw is None:
        return None
    try:
        peer = await app.resolve_peer(target_chat)
        await app.invoke(
            raw.functions.channels.CreateForumTopic(
                channel=peer,
                title=title,
                random_id=random.getrandbits(63),
            )
        )
    except Exception as exc:
        LOGS.warning("Could not create forum topic %r in %s: %s", title, target_chat, exc)
        return None
    refreshed = await _list_topics_raw(app, target_chat)
    return refreshed.get(title)


async def _copy_one(app, source_chat, target_chat, message_id: int, thread_id=None):
    kwargs = {
        "chat_id": target_chat,
        "from_chat_id": source_chat,
        "message_id": message_id,
    }
    if thread_id:
        kwargs["message_thread_id"] = thread_id
    try:
        return await app.copy_message(**kwargs)
    except TypeError:
        kwargs.pop("message_thread_id", None)
        return await app.copy_message(**kwargs)


async def _delete_batch(app, chat_id, ids: Iterable[int]) -> int:
    batch = list(ids)
    if not batch:
        return 0
    await app.delete_messages(chat_id, batch, revoke=True)
    return len(batch)


async def _sleep_for_flood(error):
    seconds = int(getattr(error, "value", 0) or getattr(error, "x", 0) or 0)
    if seconds > 0:
        await asyncio.sleep(seconds + 1)
    return seconds


def _summary(counter: Counter) -> str:
    if not counter:
        return "`nothing matched`"
    return ", ".join(f"`{key}`: `{value}`" for key, value in sorted(counter.items()))


def _range_text(args: ParsedArgs) -> str:
    start = args.start if args.start else "first"
    stop = args.stop if args.stop else "latest"
    return f"{start} -> {stop}"


@ultroid_cmd(pattern="cloner( (.*)|$)", fullsudo=True)
async def cloner(event):
    """Clone source chat history into target chat using PyroBlack."""

    args = _parse_args(event.pattern_match.group(1).strip())
    if len(args.positionals) < 2:
        return await event.eor(
            f"**Usage:** `{HNDLR}cloner <source> <target> "
            "[--types text,photo,video] [--exclude gif] [--start id] [--stop id] [--dry]`"
        )
    source_chat, target_chat = args.positionals[:2]
    status = await event.eor("`Starting PyroBlack clone...`")
    app = event.client
    ids, counts = await _collect_message_ids(app, source_chat, args)
    if args.dry:
        return await status.eor(
            f"**Clone preview**\n"
            f"Source: `{source_chat}`\nTarget: `{target_chat}`\n"
            f"Range: `{_range_text(args)}`\nMatched: `{len(ids)}`\n{_summary(counts)}"
        )
    copied = 0
    failed = 0
    topic_cache: Dict[int, Optional[int]] = {}
    for message_id in ids:
        try:
            message = await app.get_messages(source_chat, message_id)
            source_thread = _thread_id(message) if args.topics else None
            target_thread = None
            if source_thread:
                if source_thread not in topic_cache:
                    topic_cache[source_thread] = await _ensure_topic(
                        app,
                        target_chat,
                        await _topic_title(app, source_chat, source_thread) or "Topic",
                    )
                target_thread = topic_cache[source_thread]
            await _copy_one(app, source_chat, target_chat, message_id, target_thread)
            copied += 1
        except Exception as exc:
            flood_wait = getattr(errors, "FloodWait", None) if errors else None
            if flood_wait and isinstance(exc, flood_wait):
                await _sleep_for_flood(exc)
                try:
                    await _copy_one(app, source_chat, target_chat, message_id)
                    copied += 1
                except Exception as retry_exc:
                    failed += 1
                    LOGS.warning("Clone failed for %s: %s", message_id, retry_exc)
            else:
                failed += 1
                LOGS.warning("Clone failed for %s: %s", message_id, exc)
        if (copied + failed) % 25 == 0:
            await status.eor(
                f"**Cloning...** `{copied + failed}/{len(ids)}`\n"
                f"Copied: `{copied}` | Failed: `{failed}`"
            )
            await asyncio.sleep(0)
    await status.eor(
        f"**Clone complete**\nCopied: `{copied}`\nFailed: `{failed}`\n"
        f"Matched: `{len(ids)}`\n{_summary(counts)}"
    )


@ultroid_cmd(pattern="cleanchat( (.*)|$)", fullsudo=True)
async def cleanchat(event):
    """Delete selected message types from a chat using PyroBlack."""

    args = _parse_args(event.pattern_match.group(1).strip())
    chat = args.positionals[0] if args.positionals else event.chat_id
    if not args.types and not args.exclude:
        return await event.eor(
            f"**Usage:** `{HNDLR}cleanchat [chat] --types text,photo,video "
            "[--start id] [--stop id] [--dry] [--yes]`\n"
            "`--yes` is required for deletion. Use `--dry` to preview.`"
        )
    status = await event.eor("`Scanning chat for cleanup...`")
    app = event.client
    ids, counts = await _collect_message_ids(app, chat, args)
    if args.dry or not args.yes:
        return await status.eor(
            f"**Clean preview**\nChat: `{chat}`\nRange: `{_range_text(args)}`\n"
            f"Matched: `{len(ids)}`\n{_summary(counts)}\n\n"
            f"Run again with `--yes` to delete."
        )
    deleted = 0
    failed = 0
    for index in range(0, len(ids), 100):
        batch = ids[index : index + 100]
        try:
            deleted += await _delete_batch(app, chat, batch)
        except Exception as exc:
            flood_wait = getattr(errors, "FloodWait", None) if errors else None
            if flood_wait and isinstance(exc, flood_wait):
                await _sleep_for_flood(exc)
                try:
                    deleted += await _delete_batch(app, chat, batch)
                except Exception as retry_exc:
                    failed += len(batch)
                    LOGS.warning("Clean retry failed for batch %s: %s", batch[:1], retry_exc)
            else:
                failed += len(batch)
                LOGS.warning("Clean failed for batch %s: %s", batch[:1], exc)
        await status.eor(
            f"**Cleaning...** `{min(index + 100, len(ids))}/{len(ids)}`\n"
            f"Deleted: `{deleted}` | Failed: `{failed}`"
        )
    await status.eor(
        f"**Clean complete**\nDeleted: `{deleted}`\nFailed: `{failed}`\n{_summary(counts)}"
    )


@ultroid_cmd(pattern="msgscan( (.*)|$)", fullsudo=True)
async def msgscan(event):
    """Count message types in a chat/range before clone or cleanup."""

    args = _parse_args(event.pattern_match.group(1).strip())
    chat = args.positionals[0] if args.positionals else event.chat_id
    status = await event.eor("`Scanning message types...`")
    app = event.client
    _, counts = await _collect_message_ids(app, chat, args)
    await status.eor(
        f"**Message scan**\nChat: `{chat}`\nRange: `{_range_text(args)}`\n{_summary(counts)}"
    )
