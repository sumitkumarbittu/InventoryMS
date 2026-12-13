"""Cookie sessions validated against current account and role state."""

import hashlib
import hmac
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import Engine, text

from backend.app.deps import get_engine
from backend.app.settings import Settings, get_settings

SESSION_COOKIE = "ims_session"


@dataclass(frozen=True)
class Principal:
    user_id: int | None
    subject: str
    role: str
    token_id: int | None = None
    expires_at: str | None = None
    session_digest: bytes | None = None


def require_browser_request(request: Request) -> None:
    # A cross-origin page cannot send a custom header without allowed CORS.
    if request.headers.get("X-IMS-Request") != "workspace":
        raise HTTPException(403, "Expected a workspace request")


def _principal(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    engine: Annotated[Engine, Depends(get_engine)],
) -> Principal:
    session_secret = request.cookies.get(SESSION_COOKIE)
    if session_secret and len(session_secret) <= 128:
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            require_browser_request(request)
        digest = hashlib.sha256(session_secret.encode()).digest()
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            row = connection.execute(text("""
                SELECT u.user_id, u.subject, u.role, s.expires_at
                FROM ims.app_sessions AS s JOIN ims.app_users AS u USING (user_id)
                WHERE s.session_digest = :digest AND s.revoked_at IS NULL
                  AND s.expires_at > now() AND u.disabled_at IS NULL
            """), {"digest": digest}).mappings().first()
        if row:
            return Principal(row["user_id"], row["subject"], row["role"],
                             expires_at=row["expires_at"].isoformat(), session_digest=digest)
    if settings.environment != "test":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue")
    # Legacy bearer values are confined to existing isolated API fixtures.
    scheme, _, provided = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not provided or len(provided) > 512:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid bearer token")
    token_hash = hashlib.sha256(provided.encode()).digest()
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        row = connection.execute(text("""
            SELECT u.user_id, u.subject, u.role, t.token_id, t.expires_at
            FROM ims.access_tokens AS t
            JOIN ims.app_users AS u ON u.user_id = t.user_id
            WHERE t.token_hash = :token_hash AND t.revoked_at IS NULL
              AND t.expires_at > now() AND u.disabled_at IS NULL
        """), {"token_hash": token_hash}).mappings().first()
    if row:
        return Principal(row["user_id"], row["subject"], row["role"],
                         row["token_id"], row["expires_at"].isoformat())
    for role, secret in (("writer", settings.write_token), ("reader", settings.read_token)):
        if secret and hmac.compare_digest(provided, secret.get_secret_value()):
            return Principal(None, f"test-{role}", role)
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid bearer token")


def require_reader(principal: Annotated[Principal, Depends(_principal)]) -> Principal:
    return principal


def require_writer(principal: Annotated[Principal, Depends(_principal)]) -> Principal:
    if principal.role != "writer":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Writer role required")
    return principal
