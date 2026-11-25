"""Bounded reading of uploaded files.

``UploadFile.read()`` buffers the whole request body in memory. A request that
claims to be 5 MB can still deliver gigabytes, so every upload is read in
bounded chunks and rejected as soon as it crosses its limit, before the data is
held in memory in full.
"""
from __future__ import annotations

from fastapi import HTTPException, UploadFile, status

CHUNK_SIZE = 64 * 1024


def _too_large(max_bytes: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        detail=f"File exceeds the {max_bytes // (1024 * 1024)} MB upload limit",
    )


async def read_upload_limited(upload: UploadFile, *, max_bytes: int) -> bytes:
    """Read an upload without ever buffering more than ``max_bytes``.

    The declared size is rejected up front when available, then the stream is
    read incrementally so a lying or absent Content-Length is still capped.
    """
    if max_bytes <= 0:
        raise _too_large(max_bytes)
    if upload.size is not None and upload.size > max_bytes:
        raise _too_large(max_bytes)

    buffer = bytearray()
    while True:
        chunk = await upload.read(CHUNK_SIZE)
        if not chunk:
            break
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            raise _too_large(max_bytes)
    return bytes(buffer)
