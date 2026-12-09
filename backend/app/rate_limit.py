from datetime import datetime, timezone
from collections.abc import Callable
from hashlib import sha256

from fastapi import Depends, HTTPException, Request, Response
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

from .auth import get_current_user
from .database import get_database


async def _consume_limit(
    *,
    scope: str,
    identity: str,
    limit: int,
    window_seconds: int,
    response: Response,
) -> None:
    now = datetime.now(timezone.utc)
    now_seconds = int(now.timestamp())
    window_start = now_seconds // window_seconds * window_seconds
    bucket_id = sha256(f"{scope}:{identity}:{window_start}".encode()).hexdigest()
    retry_after = max(1, window_start + window_seconds - now_seconds)
    expires_at = datetime.fromtimestamp(
        window_start + (window_seconds * 2), timezone.utc
    )

    try:
        collection = get_database().rate_limits
        try:
            await collection.update_one(
                {"_id": bucket_id},
                {"$setOnInsert": {"count": 0, "expiresAt": expires_at}},
                upsert=True,
            )
        except DuplicateKeyError:
            # Another API worker created this bucket concurrently.
            pass

        result = await collection.find_one_and_update(
            {"_id": bucket_id, "count": {"$lt": limit}},
            {"$inc": {"count": 1}},
            return_document=ReturnDocument.AFTER,
        )
    except (PyMongoError, RuntimeError) as error:
        raise HTTPException(
            status_code=503,
            detail="Request limits are temporarily unavailable. Please try again.",
        ) from error

    if result is None:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
        )

    response.headers["X-RateLimit-Limit"] = str(limit)
    response.headers["X-RateLimit-Remaining"] = str(max(0, limit - result["count"]))


def rate_limit_by_ip(
    scope: str,
    limit: int,
    window_seconds: int,
) -> Callable:
    async def enforce(request: Request, response: Response) -> None:
        client_host = request.client.host if request.client else "unknown"
        await _consume_limit(
            scope=scope,
            identity=client_host,
            limit=limit,
            window_seconds=window_seconds,
            response=response,
        )

    return enforce


def rate_limit_by_user(
    scope: str,
    limit: int,
    window_seconds: int,
) -> Callable:
    async def enforce(response: Response, user: dict = Depends(get_current_user)) -> None:
        await _consume_limit(
            scope=scope,
            identity=str(user["_id"]),
            limit=limit,
            window_seconds=window_seconds,
            response=response,
        )

    return enforce
