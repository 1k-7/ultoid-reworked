# Ultroid - UserBot
# Copyright (C) 2021-2026 TeamUltroid
#
# PyroBlack upload/download compatibility helpers.


async def _progress(progress_callback, current, total):
    if progress_callback:
        result = progress_callback(current, total)
        if hasattr(result, "__await__"):
            await result


async def upload_file(client, file, filename=None, progress_callback=None, **kwargs):
    """Return a PyroBlack-sendable file object/path."""

    if progress_callback:
        await _progress(progress_callback, 1, 1)
    return getattr(file, "name", None) or filename or file


async def download_file(client, location, out, progress_callback=None, **kwargs):
    """Download media with PyroBlack and mirror the old helper signature."""

    target = getattr(out, "name", out)
    downloaded = await client.download_media(location, file_name=target)
    if progress_callback:
        await _progress(progress_callback, 1, 1)
    return downloaded
