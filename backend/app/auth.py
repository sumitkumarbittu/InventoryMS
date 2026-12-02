"""Server-side bearer tokens with explicit reader and writer roles."""

import hmac
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.settings import Settings, get_settings

bearer = HTTPBearer(auto_error=False)


def _role(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bearer token required")
    provided = credentials.credentials
    writer = settings.write_token.get_secret_value() if settings.write_token else ""
    reader = settings.read_token.get_secret_value() if settings.read_token else ""
    if writer and hmac.compare_digest(provided, writer):
        return "writer"
    if reader and hmac.compare_digest(provided, reader):
        return "reader"
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid bearer token")


def require_reader(role: Annotated[str, Depends(_role)]) -> str:
    return role


def require_writer(role: Annotated[str, Depends(_role)]) -> str:
    if role != "writer":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Writer role required")
    return role
