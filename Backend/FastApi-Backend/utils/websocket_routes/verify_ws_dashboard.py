from asyncio import timeout
from os import environ
from typing import Annotated

import jwt
from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, ValidationError

from utils.jwt_authentication import decode_dashboard_token


class WebsocketToken(BaseModel):
    token: Annotated[str, Field(strict=True, min_length=1)]


async def verify_organization_membership(operator_id: str):
    raise NotImplementedError("Organization membership verification is not implemented yet")


async def authenticate_dashboard_operator(websocket: WebSocket) -> bool:
    """Accept a trusted Dashboard connection and authenticate its first message."""
    origin = websocket.headers.get("origin")
    if origin != environ["DASHBOARD_JWT_ISSUER"]:
        await websocket.close()
        return False

    await websocket.accept()
    try:
        async with timeout(delay=5):
            data = await websocket.receive_text()
            jwt_token = WebsocketToken.model_validate_json(data)

        claims = decode_dashboard_token(jwt_token.token, websocket.app.state.jwk)
        websocket.state.operator_id = claims["sub"]
        websocket.state.expires_at = claims["exp"]
        
        
    except TimeoutError:
        await websocket.close(code=1008, reason="Authentication timeout")
        return False
    except (ValidationError, jwt.InvalidTokenError, KeyError):
        await websocket.close(code=1008, reason="Authentication failed")
        return False
    except WebSocketDisconnect:
        return False

    return True
