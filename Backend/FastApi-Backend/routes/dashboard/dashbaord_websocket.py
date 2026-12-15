from fastapi import APIRouter, WebSocket, Query
from typing import Annotated
from utils.websocket_routes.verify_ws_dashboard import authenticate_dashboard_operator


websocket_router = APIRouter(prefix="/dashboard")


@websocket_router.websocket("/ws")
async def threads_websocket(
    websocket: WebSocket,
    organization_id: Annotated[str, Query(min_length=1, max_length=2000)]
) -> None:
    if not await authenticate_dashboard_operator(websocket):
        return

    # Close cleanly until organization authorization and the event loop are in place.
    await websocket.close(code=1000)
