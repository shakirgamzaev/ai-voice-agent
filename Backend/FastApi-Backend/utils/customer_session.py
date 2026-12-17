from collections.abc import Iterator
from os import getenv
from typing import Annotated
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy import func
from sqlmodel import Session, col, select, update

from models.db.customer_session import CUSTOMER_SESSION_TTL, CustomerSession
from models.db.customer_user import CustomerUser
from models.db.thread import Thread
from utils.database import get_session


CUSTOMER_SESSION_COOKIE = "mira_customer_session"


def require_customer_id(
    session: Annotated[Session, Depends(get_session, scope="function")],
    session_cookie: Annotated[str | None, Cookie(alias=CUSTOMER_SESSION_COOKIE)] = None,
) -> UUID:
    if session_cookie:
        customer_id = session.exec(
            select(CustomerSession.customer_user_id).where(
                col(CustomerSession.id) == CustomerSession.hash_token(session_cookie),
                col(CustomerSession.expires_at) > func.clock_timestamp(),
            )
        ).one_or_none()
        if customer_id is not None:
            return customer_id
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Valid customer session required")


def set_customer_session_cookie(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        key=CUSTOMER_SESSION_COOKIE,
        value=token,
        max_age=int(CUSTOMER_SESSION_TTL.total_seconds()),
        httponly=True,
        secure=request.url.scheme == "https" or getenv("CUSTOMER_SESSION_COOKIE_SECURE") == "true",
        samesite="lax",
    )


def require_thread_session(
    thread_id: UUID,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
) -> Iterator[str]:
    token = request.cookies.get(CUSTOMER_SESSION_COOKIE)
    if not token:
        print("require_thread_session: Customer failed to supply a session cookie")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Valid customer session required")

    valid_session = (
        col(CustomerSession.id) == CustomerSession.hash_token(token),
        col(CustomerSession.expires_at) > func.clock_timestamp(),
    )
    # Commit the renewal only when the authorized message handler succeeds.
    with session.begin():
        renewed = session.exec(
            update(CustomerSession)
            .where(
                *valid_session,
                col(Thread.id) == thread_id,
                col(Thread.customer_user_id) == col(CustomerSession.customer_user_id),
                col(CustomerUser.id) == col(Thread.customer_user_id),
            )
            .values(expires_at=func.clock_timestamp() + CUSTOMER_SESSION_TTL)
            .returning(col(CustomerUser.organization_id))
            .execution_options(synchronize_session=False)
        )
        organization_id: str | None = renewed.scalar_one_or_none()
        if organization_id is None:
            if session.exec(select(CustomerSession.id).where(*valid_session)).first() is None:
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Valid customer session required")
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Thread not found")

        set_customer_session_cookie(request, response, token)
        yield organization_id
