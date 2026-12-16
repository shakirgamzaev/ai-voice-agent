from datetime import datetime
from uuid import UUID
from typing import Literal
from pydantic import BaseModel


class DashboardThread(BaseModel):
    thread_id: UUID
    thread_status: Literal["unresolved", "resolved", "escalated"]
    customer_user_id: UUID
    customer_name: str
    created_at: datetime
    latest_message_text: str | None
    latest_message_at: datetime | None
