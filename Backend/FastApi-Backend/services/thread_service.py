"""Shared thread operations for Dashboard operators and the AI agent."""
import logging
from asyncio import timeout
from uuid import UUID

from redis.asyncio import Redis, RedisCluster
from redis.exceptions import RedisClusterException, RedisError
from sqlalchemy import Row
from sqlmodel import col, update
from sqlmodel.ext.asyncio.session import AsyncSession

from models.ApplicationModels.event_models.thread_status_changed_event import ThreadStatusChangedEvent
from models.db.customer_user import CustomerUser, member_table
from models.db.message import Message
from models.db.thread import Thread
from utils.publish_event import publish_dashboard_event

logger = logging.getLogger(__name__)


async def publish_thread_status_changed(
    redis: Redis | RedisCluster, updated_thread: Row[UUID, str, str]
) -> None:
    event = ThreadStatusChangedEvent(
        thread_id=updated_thread.thread_id,
        thread_status=updated_thread.thread_status,
    )
    try:
        async with timeout(2):
            await publish_dashboard_event(redis, updated_thread.organization_id, event)
    except (RedisError, RedisClusterException, TimeoutError):
        logger.exception("Could not publish thread.status_changed for thread %s", event.thread_id)


async def escalate_thread(
    session: AsyncSession, thread_id: UUID, redis: Redis | RedisCluster, *,
    message_id: UUID | None = None, operator_id: str | None = None,
):
    statement = update(Thread).where(
        col(Thread.id) == thread_id,
        col(Thread.customer_user_id) == col(CustomerUser.id),
        col(Thread.thread_status) == "unresolved",
    ).values(thread_status="escalated")
    if operator_id is not None:
        statement = statement.where(
            member_table.c.organizationId == col(CustomerUser.organization_id),
            member_table.c.userId == operator_id,
        )
    elif message_id is not None:
        statement = statement.where(
            col(Message.id) == message_id,
            col(Message.thread_id) == col(Thread.id),
            col(Message.role) == "user",
        )
    else:
        raise ValueError("Escalation requires an operator or a triggering message")
    statement = statement.returning(
        col(Thread.id).label("thread_id"),
        col(Thread.thread_status),
        col(CustomerUser.organization_id),
    )
    result = await session.exec(statement)
    updated_thread = result.one_or_none()
    await session.commit()
    if updated_thread is not None:
        await publish_thread_status_changed(redis, updated_thread)
    return updated_thread


async def resolve_thread(
    session: AsyncSession, thread_id: UUID, redis: Redis | RedisCluster, *, operator_id: str
):
    statement = update(Thread).where(
        col(Thread.id) == thread_id,
        col(Thread.customer_user_id) == col(CustomerUser.id),
        member_table.c.organizationId == col(CustomerUser.organization_id),
        member_table.c.userId == operator_id,
        col(Thread.thread_status) == "escalated",
    ).values(thread_status="resolved")
    statement = statement.returning(
        col(Thread.id).label("thread_id"),
        col(Thread.thread_status),
        col(CustomerUser.organization_id),
    )
    result = await session.exec(statement)
    updated_thread = result.one_or_none()
    await session.commit()
    if updated_thread is not None:
        await publish_thread_status_changed(redis, updated_thread)
    return updated_thread
