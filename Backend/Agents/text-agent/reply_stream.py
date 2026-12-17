import asyncio
import json
import logging
import os
from collections.abc import AsyncIterable
from contextlib import nullcontext
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

import boto3
import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from pydantic import BaseModel
import redis.asyncio as redis
from redis.exceptions import RedisClusterException, RedisError
from redis.typing import EncodableT, FieldT


logger = logging.getLogger(__name__)
REPLY_TTL_SECONDS = 60 * 60


def _reply_client() -> redis.Redis | redis.RedisCluster:
    url = os.environ["REDIS_URL"]
    if os.getenv("REDIS_CLUSTER_MODE", "").lower() == "true":
        return redis.RedisCluster.from_url(url, ssl=True)
    return redis.Redis.from_url(url)


async def _append(client: redis.Redis | redis.RedisCluster, key: str, fields: dict[FieldT, EncodableT]) -> None:
    # An interrupted reply should expire even if the producer never writes "done".
    async with client.pipeline(transaction=True) as pipe:
        pipe.xadd(key, fields)
        pipe.expire(key, REPLY_TTL_SECONDS)
        await pipe.execute()


def _database_conninfo() -> str:
    secret_arn = os.getenv("DATABASE_SECRET_ARN")
    if not secret_arn:
        return os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)

    secret = boto3.client("secretsmanager").get_secret_value(SecretId=secret_arn)
    db = json.loads(secret["SecretString"])
    return make_conninfo(
        host=db["host"], port=db["port"], dbname=db["dbname"],
        user=db["username"], password=db["password"], sslmode="require",
    )


class SavedReply(BaseModel):
    organization_id: str
    thread_id: UUID
    id: UUID
    role: Literal["assistant"]
    text: str
    reply_to_message_id: UUID
    created_at: datetime


async def _save_reply(message_id: UUID, text: str) -> SavedReply | None:
    """Return the committed reply, or None if a retry found it already saved."""
    conninfo = await asyncio.to_thread(_database_conninfo)
    async with await psycopg.AsyncConnection.connect(
        conninfo, connect_timeout=5, row_factory=dict_row
    ) as connection:
        # Serialize retries for this user message so only one assistant reply is stored.
        parent = await connection.execute(
            """SELECT m.thread_id, c.organization_id
               FROM public.messages AS m
               JOIN public.threads AS t ON t.id = m.thread_id
               JOIN public.customer_user AS c ON c.id = t.customer_user_id
               WHERE m.id = %s AND m.role = 'user'
               FOR UPDATE OF m""",
            (message_id,),
        )
        row = await parent.fetchone()
        if row is None:
            raise ValueError(f"User message {message_id} does not exist")

        inserted = await connection.execute(
            """INSERT INTO public.messages (id, thread_id, role, text, reply_to_message_id)
               SELECT %s, %s, 'assistant', %s, %s
               WHERE NOT EXISTS (
                   SELECT 1 FROM public.messages WHERE reply_to_message_id = %s AND role = 'assistant'
               )
               RETURNING id, thread_id, role, text, reply_to_message_id, created_at""",
            (uuid4(), row["thread_id"], text, message_id, message_id),
        )
        reply = await inserted.fetchone()
        if reply is None:
            return None
        return SavedReply(organization_id=row["organization_id"], **reply)


async def publish_reply(message_id: UUID | None, chunks: AsyncIterable[str]) -> None:
    """Stream chunks to the Widget and notify the Dashboard of each newly saved reply."""
    connection = _reply_client() if message_id is not None else nullcontext(None)
    async with connection as client:
        key = f"reply:{message_id}"# identifies the redis stream data structure to where to send the chunk of text output from an LLM
        parts: list[str] = []
        async for chunk in chunks:
            print(chunk, end="", flush=True)
            if client is not None:
                parts.append(chunk)
                await _append(client, key, {"type": "delta", "text": chunk})

        if client is not None and message_id is not None:
            saved_reply = await _save_reply(message_id, "".join(parts))
            await _append(client, key, {"type": "done"})

            if saved_reply is not None:
                channel = f"organization:{saved_reply.organization_id}"
                event = {
                    "type": "message.created",
                    "thread_id": str(saved_reply.thread_id),
                    "created_at": saved_reply.created_at.isoformat(),
                    "message": saved_reply.model_dump(
                        mode="json", include={"id", "role", "text", "reply_to_message_id"}
                    ),
                }
                # A missed Dashboard notification should not trigger another agent run.
                try:
                    async with asyncio.timeout(3):
                        await client.publish(channel, json.dumps(event))
                except (RedisError, RedisClusterException, TimeoutError):
                    logger.exception("Could not publish message.created for reply %s", saved_reply.id)
        print(flush=True)
