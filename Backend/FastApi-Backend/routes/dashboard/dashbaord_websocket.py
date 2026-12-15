from typing import Annotated

from fastapi import APIRouter, Depends, WebSocket

from utils.websocket_routes.verify_ws_dashboard import verify_organization_membership

websocket_router = APIRouter(prefix="/dashboard")


@websocket_router.websocket("/ws")
async def threads_websocket(
    websocket: WebSocket,
    organization_id: Annotated[str, Depends(verify_organization_membership)],
) -> None:
    await websocket.send_text("Authentication passed")
    # Close cleanly until the event loop is in place.
    while True:
        message = await websocket.receive_text()
        await websocket.send_text(f"Received: {message}")
    