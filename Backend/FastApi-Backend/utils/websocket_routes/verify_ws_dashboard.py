from asyncio import timeout
from os import environ
from typing import Annotated

import jwt
from fastapi import Depends, Query, WebSocket, WebSocketException, status
from pydantic import BaseModel, Field, ValidationError
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from models.db.customer_user import member_table
from utils.jwt_authentication import decode_dashboard_token


class WebsocketToken(BaseModel):
    token: Annotated[str, Field(strict=True, min_length=1)]


async def authenticate_dashboard_operator(websocket: WebSocket) -> str:
    """Authenticate the first message and return the verified operator ID."""
    origin = websocket.headers.get("origin")
    if origin != environ["DASHBOARD_JWT_ISSUER"]:
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid origin")

    await websocket.accept()
    try:
        async with timeout(delay=5):
            data = await websocket.receive_text()
            jwt_token = WebsocketToken.model_validate_json(data)

        claims = decode_dashboard_token(jwt_token.token, websocket.app.state.jwk)
    except TimeoutError as error:
        raise WebSocketException(
            code=status.WS_1008_POLICY_VIOLATION, reason="Authentication timeout"
        ) from error
    except (ValidationError, jwt.InvalidTokenError, KeyError) as error:
        raise WebSocketException(
            code=status.WS_1008_POLICY_VIOLATION, reason="Authentication failed"
        ) from error

    websocket.state.operator_id = claims["sub"]
    websocket.state.expires_at = claims["exp"]
    return websocket.state.operator_id


async def verify_organization_membership(
    websocket: WebSocket,
    organization_id: Annotated[str, Query(min_length=1, max_length=2000)],
    operator_id: Annotated[str, Depends(authenticate_dashboard_operator)],
) -> str:
    """Return the requested organization ID only if the operator is a member."""
    membership = (
        select(1)
        .select_from(member_table)
        .where(
            member_table.c.userId == operator_id,
            member_table.c.organizationId == organization_id,
        )
    )
    async with AsyncSession(websocket.app.state.engine) as session:
        result = await session.exec(select(membership.exists()))
        is_member = result.one()

    if not is_member:
        raise WebSocketException(
            code=status.WS_1008_POLICY_VIOLATION, reason="Organization access denied"
        )
    return organization_id
