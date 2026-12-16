from redis.asyncio import Redis, RedisCluster
from pydantic import BaseModel


async def publish_dashboard_event(
    redis: Redis | RedisCluster,
    organization_id: str,
    event: BaseModel
) -> None:
    """function that publishes any event destined for dashboard to redis pub/sub"""
    
    chanel = f"organization:{organization_id}"
    await redis.publish(chanel, event.model_dump_json())