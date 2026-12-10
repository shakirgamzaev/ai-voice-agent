from os import environ
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


def verify_jwt_token(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())],
) -> str:
    """Verify a Dashboard bearer token and return the Better Auth user ID."""
    token = credentials.credentials
    issuer = environ["DASHBOARD_JWT_ISSUER"]
    keys: jwt.PyJWKSet = request.app.state.jwk
    try:
        kid = jwt.get_unverified_header(token).get("kid")
        if not isinstance(kid, str) or not kid:
            raise jwt.InvalidTokenError("Missing signing key ID")

        claims = jwt.decode(
            token,
            keys[kid],
            algorithms=["EdDSA"],
            issuer=issuer,
            audience=issuer,
            options={"require": ["iss", "aud", "exp", "sub"]},
        )
        return claims["sub"]
    except (jwt.InvalidTokenError, KeyError) as error:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid Dashboard token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error
