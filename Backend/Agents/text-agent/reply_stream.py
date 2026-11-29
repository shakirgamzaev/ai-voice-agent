import os
from collections.abc import AsyncIterable
from contextlib import nullcontext
from uuid import UUID, uuid4

import psycopg
import redis.asyncio as redis
from redis.typing import EncodableT, FieldT


REPLY_TTL_SECONDS = 60 * 60


async def _append(client: redis.Redis, key: str, fields: dict[FieldT, EncodableT]) -> None:
    # An interrupted reply should expire even if the producer never writes "done".
    async with client.pipeline(transaction=True) as pipe:
        pipe.xadd(key, fields)
        pipe.expire(key, REPLY_TTL_SECONDS)
        await pipe.execute()


async def _save_reply(message_id: UUID, text: str) -> None:
    database_url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    async with await psycopg.AsyncConnection.connect(database_url, connect_timeout=5) as connection:
        # Serialize retries for this user message so only one assistant reply is stored.
        parent = await connection.execute(
            "SELECT thread_id FROM public.messages WHERE id = %s AND role = 'user' FOR UPDATE",
            (message_id,),
        )
        row = await parent.fetchone()
        if row is None:
            raise ValueError(f"User message {message_id} does not exist")
        await connection.execute(
            """INSERT INTO public.messages (id, thread_id, role, text, reply_to_message_id)
               SELECT %s, %s, 'assistant', %s, %s
               WHERE NOT EXISTS (
                   SELECT 1 FROM public.messages WHERE reply_to_message_id = %s AND role = 'assistant'
               )""",
            (uuid4(), row[0], text, message_id, message_id),
        )


async def publish_reply(message_id: UUID | None, chunks: AsyncIterable[str]) -> None:
    """Print each text delta and publish addressed replies for the Widget."""
    connection = (
        redis.from_url(os.environ["REDIS_URL"])
        if message_id is not None
        else nullcontext(None)
    )
    async with connection as client:
        key = f"reply:{message_id}"# identifies the redis stream data structure to where to send the chunk of text output from an LLM
        parts: list[str] = []
        async for chunk in chunks:
            print(chunk, end="", flush=True)
            if client is not None:
                parts.append(chunk)
                await _append(client, key, {"type": "delta", "text": chunk})

        if client is not None and message_id is not None:
            await _save_reply(message_id, "".join(parts))
            await _append(client, key, {"type": "done"})
        print(flush=True)
