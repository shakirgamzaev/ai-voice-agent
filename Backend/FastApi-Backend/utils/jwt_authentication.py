from os import environ
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


def decode_dashboard_token(
    token: str, 
    keys: jwt.PyJWKSet
) -> dict[str, Any]:
    issuer = environ["DASHBOARD_JWT_ISSUER"]
    kid = jwt.get_unverified_header(token).get("kid")
    if not isinstance(kid, str) or not kid:
        raise jwt.InvalidTokenError("Missing signing key ID")
    return jwt.decode(
        token,
        keys[kid],
        algorithms=["EdDSA"],
        issuer=issuer,
        audience=issuer,
        options={"require": ["iss", "aud", "exp", "sub"]}
    )



def verify_jwt_token(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials, Depends(HTTPBearer())
    ],
) -> str:
    try:
        claims = decode_dashboard_token(
            credentials.credentials,
            request.app.state.jwk
        )
        return claims["sub"]
    except (jwt.InvalidTokenError, KeyError) as error:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid Dashboard token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error
