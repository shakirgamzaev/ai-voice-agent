
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from models.ApplicationModels.MessagesIn import HistoryMessage


class MessageCreatedEvent(BaseModel):
    type: Literal["message.created"] = "message.created"
    thread_id: UUID
    created_at: datetime
    message: HistoryMessage