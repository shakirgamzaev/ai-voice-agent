from typing import Annotated
from redis.asyncio import Redis, RedisCluster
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
    redis: Redis | RedisCluster = websocket.app.state.redis
    channel = f"organization:{organization_id}"
    
    async with redis.pubsub() as pubsub:
        await pubsub.subscribe(channel)
        async for event in pubsub.listen():
            if event["type"] == "message":
                print(f"redis pub sub message: {event["data"]} ")
                await websocket.send_text(event["data"])
    