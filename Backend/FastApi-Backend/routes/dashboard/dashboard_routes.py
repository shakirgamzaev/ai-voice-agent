from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import Nullable, text
from sqlalchemy.orm import aliased
from sqlmodel import Session, col, select

from models.ApplicationModels.MessagesIn import HistoryMessage
from models.ApplicationModels.dashboard_thread import DashboardThread
from models.db.customer_user import CustomerUser, member_table
from models.db.message import Message
from models.db.thread import Thread
from utils.database import get_session
from utils.jwt_authentication import verify_jwt_token


dashboard_router = APIRouter(prefix="/dashboard", dependencies=[Depends(verify_jwt_token)])

#user_id, which is the id of the operator, 
@dashboard_router.get("/threads")
async def get_threads(
    organization_id: Annotated[str, Query(min_length=1, max_length=2000)],
    operator_id: Annotated[str, Depends(verify_jwt_token)],
    session: Annotated[Session, Depends(get_session)],
    response: Response,
    thread_status: Literal["resolved", "unresolved", "escalated"] | None = None,
) -> list[DashboardThread]:
    """List the selected organization's threads, newest activity first."""
    threads = await run_in_threadpool(_load_threads, session, organization_id, operator_id)
    response.headers["Cache-Control"] = "private, no-store"
    return threads


def _load_threads(session: Session, organization_id: str, operator_id: str) -> list[DashboardThread]:
    statement = text("""
        SELECT  t.id AS thread_id, 
                t.thread_status,
                c.id AS customer_user_id, c.name AS customer_name,
               t.created_at, latest.text AS latest_message_text,
               latest.created_at AS latest_message_at
        FROM public.threads AS t
        JOIN public.customer_user AS c ON c.id = t.customer_user_id
        LEFT JOIN LATERAL (
            SELECT m.text, m.created_at
            FROM public.messages AS m
            WHERE m.thread_id = t.id
            ORDER BY m.created_at DESC, m.id DESC
            LIMIT 1
        ) AS latest ON true
        WHERE c.organization_id = :organization_id
          AND EXISTS (
              SELECT 1 FROM authentication.member AS member
              WHERE member."userId" = :operator_id
                AND member."organizationId" = c.organization_id
          )
        ORDER BY COALESCE(latest.created_at, t.created_at) DESC, t.id DESC
    """)
    params = {"organization_id": organization_id, "operator_id": operator_id}
    connection = session.connection()
    rows = connection.execute(statement, params).mappings()
    threads = [DashboardThread.model_validate(row) for row in rows]
    if not threads:
        # An empty result can mean the inbox is empty or the operator has no access.
        membership = text("""
            SELECT 1 FROM authentication.member
            WHERE "userId" = :operator_id AND "organizationId" = :organization_id
            LIMIT 1
        """)
        if connection.execute(membership, params).first() is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Organization access denied")
    return threads


@dashboard_router.get("/threads/{thread_id}/messages")
async def getMessagesForThread(
    thread_id: UUID,
    session: Annotated[Session, Depends(get_session)],
    operator_id: Annotated[str, Depends(verify_jwt_token)],
    response: Response,
    limit: Annotated[int | None, Query(gt=0)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[HistoryMessage]:
    """Return the requested page of an operator's conversation, oldest message first."""
    # Page only the messages so an empty page still preserves the authorized thread.
    page = (
        select(Message)
        .where(col(Message.thread_id) == thread_id)
        .order_by(col(Message.created_at).desc(), col(Message.id).desc())
        .limit(limit)
        .offset(offset)
        .subquery()
    )
    page_message = aliased(Message, page)
    sql_statement = (
        select(Nullable(page_message))
        .select_from(Thread)
        .join(CustomerUser, col(Thread.customer_user_id) == col(CustomerUser.id))
        .join(member_table, col(CustomerUser.organization_id) == member_table.c.organizationId)
        .outerjoin(page_message, col(page_message.thread_id) == col(Thread.id))
        .where(col(Thread.id) == thread_id, member_table.c.userId == operator_id)
        .order_by(col(page_message.created_at), col(page_message.id))
    )

    def fetch_messages() -> list[HistoryMessage]:
        rows = session.exec(sql_statement).unique().all()
        if not rows:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Thread not found")
        return [HistoryMessage.model_validate(row, from_attributes=True) for row in rows if row is not None]

    response.headers["Cache-Control"] = "private, no-store"
    return await run_in_threadpool(fetch_messages)
