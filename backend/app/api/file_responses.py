"""Private file responses with safe inline disposition headers."""
from __future__ import annotations

from urllib.parse import quote

from fastapi.responses import StreamingResponse

PRIVATE_FILE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "private, no-store",
}


def inline_file_response(content: bytes, content_type: str, filename: str) -> StreamingResponse:
    """Stream bytes back to the client.

    Streaming keeps uploads larger than a platform's buffered response limit
    (for example Vercel's 4.5 MB) downloadable; the bytes and headers are
    identical to a plain ``Response``.
    """
    safe_ascii = filename.encode("ascii", "replace").decode("ascii").replace('"', "'")
    disposition = (
        f'inline; filename="{safe_ascii}"; '
        f"filename*=UTF-8''{quote(filename, safe='')}"
    )
    return StreamingResponse(
        iter((content,)),
        media_type=content_type,
        headers={**PRIVATE_FILE_HEADERS, "Content-Disposition": disposition},
    )
