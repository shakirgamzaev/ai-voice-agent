from typing import Annotated
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, status
from pydantic import AfterValidator, StringConstraints
from sqlalchemy import func
from sqlmodel import Session, col, select

from models.db.customer_session import CustomerSession
from models.db.message import Message
from models.db.thread import Thread
from utils.customer_session import CUSTOMER_SESSION_COOKIE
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
    session_cookie: Annotated[str | None, Cookie(alias=CUSTOMER_SESSION_COOKIE)] = None,
) -> UUID:
    if not session_cookie:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Valid customer session required")

    token_hash = CustomerSession.hash_token(session_cookie)
    statement = select(CustomerSession.customer_user_id).where(
        col(CustomerSession.id) == token_hash,
        col(CustomerSession.expires_at) > func.clock_timestamp(),
    )
    customer_user_id = session.exec(statement).one_or_none()
    if customer_user_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Valid customer session required")

    owned_message = (
        select(Message.id)
        .join(Thread, col(Message.thread_id) == col(Thread.id))
        .where(col(Message.id) == message_id, col(Thread.customer_user_id) == customer_user_id)
    )
    if session.exec(owned_message).one_or_none() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found")

    return customer_user_id
