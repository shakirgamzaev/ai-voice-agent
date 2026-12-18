"""when either the dashboard operator or an ai agent escalates the thread status, this model is what redis pub/sub will have"""

from typing import Literal
from uuid import UUID
from pydantic import BaseModel


class ThreadStatusChangedEvent(BaseModel):
    type: Literal["thread.status_changed"] = "thread.status_changed"
    thread_id: UUID
    thread_status: Literal["unresolved", "escalated", "resolved"]