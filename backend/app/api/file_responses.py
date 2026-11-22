"""Private file responses with safe inline disposition headers."""
from __future__ import annotations

from urllib.parse import quote

from fastapi import Response

PRIVATE_FILE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "private, no-store",
}


def inline_file_response(content: bytes, content_type: str, filename: str) -> Response:
    safe_ascii = filename.encode("ascii", "replace").decode("ascii").replace('"', "'")
    disposition = (
        f'inline; filename="{safe_ascii}"; '
        f"filename*=UTF-8''{quote(filename, safe='')}"
    )
    return Response(
        content=content,
        media_type=content_type,
        headers={**PRIVATE_FILE_HEADERS, "Content-Disposition": disposition},
    )
