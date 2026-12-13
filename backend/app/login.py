"""Password sign-in and HttpOnly session cookies."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import Engine, text

from backend.app.auth import (
    SESSION_COOKIE,
    Principal,
    require_browser_request,
    require_reader,
)
from backend.app.deps import get_engine
from backend.app.passwords import MAX_LENGTH, MIN_LENGTH, new_password, verify_password
from backend.app.settings import Settings, get_settings

router = APIRouter(prefix="/api/v1", tags=["system"])
SESSION_AGE = 8 * 60 * 60
FAILURE_WINDOW = timedelta(minutes=10)
# Bound expensive password work per process, including unknown users.
password_slots = BoundedSemaphore(4)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.@+-]*$")
    password: SecretStr = Field(min_length=1, max_length=MAX_LENGTH)


def identity(principal: Principal) -> dict[str, object]:
    return {"success": True, "data": {
        "subject": principal.subject, "role": principal.role,
        "can_write": principal.role == "writer", "expires_at": principal.expires_at,
    }}


def start_session(engine: Engine, credentials: LoginRequest, previous: str | None) -> tuple[str, Principal]:
    with engine.begin() as connection:
        row = connection.execute(text("""
            SELECT u.user_id, u.subject, u.role, c.salt, c.password_hash,
                   c.failed_attempts, c.retry_after
              FROM ims.app_users AS u JOIN ims.password_credentials AS c USING (user_id)
             WHERE u.subject = :subject AND u.disabled_at IS NULL
             FOR UPDATE OF c
        """), {"subject": credentials.user_id}).mappings().first()
        now = datetime.now(UTC)
        active_window = bool(row and row["retry_after"] and row["retry_after"] > now)
        if row and active_window and row["failed_attempts"] >= 5:
            raise HTTPException(429, "Too many sign-in attempts. Try again in a few minutes.")
        valid = verify_password(credentials.password.get_secret_value(), row["salt"] if row else bytes(16),
                                row["password_hash"] if row else bytes(32))
        if row and valid:
            connection.execute(text("""
                UPDATE ims.password_credentials SET failed_attempts = 0, retry_after = NULL
                WHERE user_id = :user_id
            """), {"user_id": row["user_id"]})
            if previous and len(previous) <= 128:
                connection.execute(text("""
                    UPDATE ims.app_sessions SET revoked_at = now()
                    WHERE session_digest = :digest AND revoked_at IS NULL
                """), {"digest": sha256(previous.encode()).digest()})
            secret = token_urlsafe(32)
            expires = now + timedelta(seconds=SESSION_AGE)
            digest = sha256(secret.encode()).digest()
            connection.execute(text("""
                INSERT INTO ims.app_sessions (session_digest, user_id, expires_at)
                VALUES (:digest, :user_id, :expires)
            """), {"digest": digest, "user_id": row["user_id"], "expires": expires})
            return secret, Principal(row["user_id"], row["subject"], row["role"],
                                     expires_at=expires.isoformat(), session_digest=digest)
        if row:
            connection.execute(text("""
                UPDATE ims.password_credentials SET failed_attempts = :attempts, retry_after = :until
                WHERE user_id = :user_id
            """), {
                "user_id": row["user_id"],
                "attempts": row["failed_attempts"] + 1 if active_window else 1,
                "until": row["retry_after"] if active_window else now + FAILURE_WINDOW,
            })
    raise HTTPException(401, "Invalid user ID or password")


@router.post("/login")
def login(credentials: LoginRequest, request: Request, response: Response,
          engine: Annotated[Engine, Depends(get_engine)],
          settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, object]:
    require_browser_request(request)
    if not password_slots.acquire(blocking=False):
        raise HTTPException(429, "Sign-in is busy. Try again shortly.")
    try:
        secret, principal = start_session(engine, credentials, request.cookies.get(SESSION_COOKIE))
    finally:
        password_slots.release()
    response.set_cookie(SESSION_COOKIE, secret, max_age=SESSION_AGE, path="/api/v1",
                        httponly=True, secure=settings.environment == "production", samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    return identity(principal)


@router.post("/signup", status_code=201)
def signup(credentials: LoginRequest, request: Request,
           engine: Annotated[Engine, Depends(get_engine)],
           settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, object]:
    require_browser_request(request)
    if settings.environment != "development" or not settings.demo_signup:
        raise HTTPException(404, "Account creation is unavailable")
    password = credentials.password.get_secret_value()
    if len(password) < MIN_LENGTH:
        raise HTTPException(422, f"Use at least {MIN_LENGTH} characters for your password")
    if not password_slots.acquire(blocking=False):
        raise HTTPException(429, "Account creation is busy. Try again shortly.")
    try:
        salt, password_hash = new_password(password)
        with engine.begin() as connection:
            created = connection.execute(text("SELECT ims.register_demo_viewer(:subject, :salt, :hash)"),
                {"subject": credentials.user_id, "salt": salt, "hash": password_hash}).scalar_one()
    finally:
        password_slots.release()
    if not created:
        raise HTTPException(409, "Account could not be created. Try a different user ID.")
    return {"success": True, "data": {"role": "reader"}}


@router.get("/session")
def session(response: Response, principal: Annotated[Principal, Depends(require_reader)]) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    return identity(principal)


@router.post("/logout")
def logout(response: Response, principal: Annotated[Principal, Depends(require_reader)],
           engine: Annotated[Engine, Depends(get_engine)],
           settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, bool]:
    with engine.begin() as connection:
        if principal.session_digest is not None:
            connection.execute(text("""
                UPDATE ims.app_sessions SET revoked_at = now()
                WHERE session_digest = :digest AND revoked_at IS NULL
            """), {"digest": principal.session_digest})
        elif principal.token_id is not None:
            # Retained isolated API fixtures authenticate with bearer credentials.
            connection.execute(text("""
                UPDATE ims.access_tokens SET revoked_at = now()
                WHERE token_id = :token_id AND user_id = :user_id AND revoked_at IS NULL
            """), {"token_id": principal.token_id, "user_id": principal.user_id})
    response.delete_cookie(SESSION_COOKIE, path="/api/v1", httponly=True,
                           secure=settings.environment == "production", samesite="strict")
    return {"success": True}
