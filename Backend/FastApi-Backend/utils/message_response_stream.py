from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from pydantic import AfterValidator, StringConstraints
from sqlmodel import Session, col, select

from models.db.message import Message
from models.db.thread import Thread
from utils.customer_session import require_customer_id
from utils.database import get_session


def _check_entry_id_range(value: str) -> str:
    if any(int(part) >= 2**64 for part in value.split("-")):
        raise ValueError("Redis entry ID components must fit in unsigned 64-bit integers")
    return value


RedisEntryId = Annotated[
    str,
    StringConstraints(pattern=r"^[0-9]{1,20}-[0-9]{1,20}$"),
    AfterValidator(_check_entry_id_range),
]


def authenticate_message_response_stream_access(
    message_id: UUID,
    session: Annotated[Session, Depends(get_session, scope="function")],
    customer_user_id: Annotated[UUID, Depends(require_customer_id)],
) -> UUID:
    owned_message = (
        select(Message.id)
        .join(Thread, col(Message.thread_id) == col(Thread.id))
        .where(col(Message.id) == message_id, col(Thread.customer_user_id) == customer_user_id)
    )
    if session.exec(owned_message).one_or_none() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found")

    return customer_user_id
