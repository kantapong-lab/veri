"""Bound request bodies while reading the ASGI stream."""
from collections.abc import AsyncIterator

from fastapi import Request


class BodyTooLarge(Exception):
    pass


async def bounded_body(request: Request, limit: int) -> AsyncIterator[bytes]:
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise BodyTooLarge
        yield chunk
