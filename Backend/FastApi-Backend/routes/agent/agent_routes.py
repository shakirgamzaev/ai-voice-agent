from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from models.db.message import Message
from models.db.thread import Thread
from services.thread_service import escalate_thread


agent_route = APIRouter(prefix="/internal/agent")


class EscalationRequest(BaseModel):
    message_id: UUID


class EscalationResponse(BaseModel):
    thread_id: UUID
    thread_status: Literal["escalated"] = "escalated"
    changed: bool


@agent_route.post("/threads/{thread_id}/escalate")
async def escalate_to_human(
    thread_id: UUID, body: EscalationRequest, request: Request
) -> EscalationResponse:
    """Escalate the conversation that triggered this agent run."""
    async with AsyncSession(request.app.state.engine) as session:
        updated = await escalate_thread(
            session, thread_id, request.app.state.redis, message_id=body.message_id
        )
        if updated is None:
            # Distinguish a harmless retry from a missing message or a closed thread.
            statement = (
                select(Thread.thread_status)
                .join(Message, col(Message.thread_id) == col(Thread.id))
                .where(
                    col(Thread.id) == thread_id,
                    col(Message.id) == body.message_id,
                    col(Message.role) == "user",
                )
            )
            current = (await session.exec(statement)).one_or_none()
            if current is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer message not found in thread")
            if current != "escalated":
                raise HTTPException(status.HTTP_409_CONFLICT, "Thread cannot be escalated")

    return EscalationResponse(thread_id=thread_id, changed=updated is not None)
