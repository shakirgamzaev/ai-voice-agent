from pydantic import BaseModel, Field
from typing import Annotated, Literal
from models.ApplicationModels.dashboard_thread import DashboardThread

class ThreadCreatedEvent(BaseModel):
    type: Literal["thread.created"] = "thread.created"
    thread: DashboardThread
