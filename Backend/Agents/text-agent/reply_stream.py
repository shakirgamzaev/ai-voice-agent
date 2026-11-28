import os
from collections.abc import AsyncIterable
from contextlib import nullcontext
from uuid import UUID

import redis.asyncio as redis
from redis.typing import EncodableT, FieldT


REPLY_TTL_SECONDS = 60 * 60


async def _append(client: redis.Redis, key: str, fields: dict[FieldT, EncodableT]) -> None:
    # An interrupted reply should expire even if the producer never writes "done".
    async with client.pipeline(transaction=True) as pipe:
        pipe.xadd(key, fields)
        pipe.expire(key, REPLY_TTL_SECONDS)
        await pipe.execute()


async def publish_reply(message_id: UUID | None, chunks: AsyncIterable[str]) -> None:
    """Print each text delta and publish addressed replies for the Widget."""
    connection = (
        redis.from_url(os.environ["REDIS_URL"])
        if message_id is not None
        else nullcontext(None)
    )
    async with connection as client:
        key = f"reply:{message_id}"# identifies the redis stream data structure to where to send the chunk of text output from an LLM
        async for chunk in chunks:
            print(chunk, end="", flush=True)
            if client is not None:
                await _append(client, key, {"type": "delta", "text": chunk})

        if client is not None:
            await _append(client, key, {"type": "done"})
        print(flush=True)
