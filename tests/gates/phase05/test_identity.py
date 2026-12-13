"""Real PostgreSQL token lifecycle, backend role enforcement and audit attribution."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import Engine, text
from sqlalchemy.engine import make_url

from backend.app.main import app
from backend.app.passwords import new_password, verify_password
from backend.app.settings import Settings, get_settings
from scripts.security.manage_users import manage_account
from tests.gates.phase03.test_operations import client, engine  # noqa: F401


def _issue(engine: Engine, subject: str, role: str, *, expired: bool = False) -> str:  # noqa: F811
    token = secrets.token_urlsafe(48)
    with engine.begin() as connection:
        user_id = connection.execute(text("""
            INSERT INTO ims.app_users (subject, role) VALUES (:subject, :role)
            RETURNING user_id
        """), {"subject": subject, "role": role}).scalar_one()
        connection.execute(text("""
            INSERT INTO ims.access_tokens (user_id, token_hash, created_at, expires_at)
            VALUES (:user_id, :token_hash, :created_at, :expires_at)
        """), {"user_id": user_id, "token_hash": hashlib.sha256(token.encode()).digest(),
                "created_at": datetime.now(UTC) - timedelta(days=2) if expired else datetime.now(UTC),
                "expires_at": datetime.now(UTC) + timedelta(days=-1 if expired else 1)})
    return token


def _header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_identity_role_audit_revocation_and_logout(client: TestClient, engine: Engine) -> None:  # noqa: F811
    reader = _issue(engine, "reader-one", "reader")
    writer = _issue(engine, "writer-one", "writer")
    second = _issue(engine, "writer-two", "writer")
    reader_session = client.get("/api/v1/session", headers=_header(reader))
    assert reader_session.status_code == 200
    assert reader_session.json()["data"]["subject"] == "reader-one"
    assert reader_session.json()["data"]["can_write"] is False
    assert reader not in str(reader_session.json())
    assert client.post("/api/v1/vendors", json={"name": "Denied"},
                       headers=_header(reader)).status_code == 403
    assert client.get("/api/v1/vendors", headers=_header(reader)).status_code == 200
    assert client.post("/api/v1/vendors", json={"name": "First"},
                       headers=_header(writer)).status_code == 201
    assert client.post("/api/v1/vendors", json={"name": "Second"},
                       headers=_header(second)).status_code == 201
    with engine.connect() as connection:
        events = connection.execute(text("""
            SELECT actor_subject, action FROM ims.audit_events ORDER BY event_id
        """)).all()
    assert events == [("writer-one", "vendor.create"), ("writer-two", "vendor.create")]
    assert client.post("/api/v1/logout", headers=_header(writer)).status_code == 200
    assert client.get("/api/v1/session", headers=_header(writer)).status_code == 401
    with engine.begin() as connection:
        connection.execute(text("""
            UPDATE ims.access_tokens SET revoked_at = now()
            WHERE token_hash = :digest
        """), {"digest": hashlib.sha256(second.encode()).digest()})
    assert client.get("/api/v1/vendors", headers=_header(second)).status_code == 401


def test_expired_disabled_and_invalid_credentials(client: TestClient, engine: Engine) -> None:  # noqa: F811
    expired = _issue(engine, "expired-one", "writer", expired=True)
    disabled = _issue(engine, "disabled-one", "writer")
    with engine.begin() as connection:
        connection.execute(text("""
            UPDATE ims.app_users SET disabled_at = now() WHERE subject = 'disabled-one'
        """))
    for token in (expired, disabled, secrets.token_urlsafe(48)):
        assert client.get("/api/v1/session", headers=_header(token)).status_code == 401
        assert client.post("/api/v1/orders", json={}, headers=_header(token)).status_code == 401


def test_production_rejects_shared_credentials() -> None:
    with pytest.raises(ValidationError, match="forbidden in production"):
        Settings(environment="production", runtime_database_url="postgresql://ims_runtime:x@localhost/db",
                 secret_key="production-only", read_token="legacy-reader")


BROWSER_HEADERS = {"X-IMS-Request": "workspace"}


def _admin_dsn(database_engine: Engine) -> str:
    return make_url(database_engine.url.render_as_string(hide_password=False)).set(
        drivername="postgresql"
    ).render_as_string(hide_password=False)


def test_production_rejects_old_bearer_and_accepts_password_session(
    client: TestClient, engine: Engine,  # noqa: F811
) -> None:
    individual = _issue(engine, "production-user", "reader")
    app.dependency_overrides[get_settings] = lambda: Settings(
        environment="production",
        runtime_database_url="postgresql://ims_runtime:unused@localhost/test",
        secret_key="test-only-secret",
    )
    credentials = {"user_id": "production-user", "password": "local-test-password"}
    with psycopg.connect(_admin_dsn(engine)) as admin:
        manage_account(admin, credentials["user_id"], None, new_password(credentials["password"]))
    with TestClient(app, base_url="https://testserver") as browser:
        assert browser.get("/api/v1/session", headers=_header(individual)).status_code == 401
        assert browser.get("/api/v1/session", headers=_header("reader-test")).status_code == 401
        assert browser.post("/api/v1/login", json=credentials).status_code == 403
        result = browser.post("/api/v1/login", json=credentials, headers=BROWSER_HEADERS)
        assert result.status_code == 200
        assert all(flag in result.headers["set-cookie"] for flag in ("HttpOnly", "Secure", "SameSite=strict"))
        assert browser.get("/api/v1/session").json()["data"]["role"] == "reader"
        assert browser.post("/api/v1/vendors", json={"name": "Denied"}, headers=BROWSER_HEADERS).status_code == 403
        assert browser.post("/api/v1/logout").status_code == 403
        assert browser.post("/api/v1/logout", headers=BROWSER_HEADERS).status_code == 200
        assert browser.get("/api/v1/session").status_code == 401


def test_password_reset_disable_and_role_guard(client: TestClient, engine: Engine) -> None:  # noqa: F811
    user_id = "operator-one"
    password = "first-local-password"
    replacement = "second-local-password"
    dsn = _admin_dsn(engine)
    with psycopg.connect(dsn) as admin:
        manage_account(admin, user_id, "writer", new_password(password))
        salt, stored = admin.execute("SELECT salt, password_hash FROM ims.password_credentials").fetchone()
        assert verify_password(password, salt, stored)
    with pytest.raises(ValueError, match="Role changes"), psycopg.connect(dsn) as admin:
        manage_account(admin, user_id, "reader", new_password(replacement))
    with TestClient(app) as browser:
        def login(value: str):
            return browser.post("/api/v1/login", headers=BROWSER_HEADERS,
                                json={"user_id": user_id, "password": value})

        assert login(password).status_code == 200
        assert browser.post("/api/v1/vendors", headers=BROWSER_HEADERS,
                            json={"name": "Password writer"}).status_code == 201
        with psycopg.connect(dsn) as admin:
            assert admin.execute("SELECT actor_subject FROM ims.audit_events").fetchone() == (user_id,)
            manage_account(admin, user_id, None, new_password(replacement))
        assert browser.get("/api/v1/session").status_code == 401
        assert login(password).status_code == 401
        for _ in range(4):
            assert login("incorrect").status_code == 401
        assert login(replacement).status_code == 429
        with psycopg.connect(dsn) as admin:
            admin.execute("UPDATE ims.password_credentials SET retry_after = now() - interval '1 minute'")
        assert login(replacement).status_code == 200
        with psycopg.connect(dsn) as admin:
            manage_account(admin, user_id, None, None)
        assert browser.get("/api/v1/session").status_code == 401
        assert login(replacement).status_code == 401


def test_demo_signup_enrolls_only_viewers(client: TestClient) -> None:  # noqa: F811
    credentials = {"user_id": "new-demo-viewer", "password": "registration-test-password"}
    assert client.post("/api/v1/signup", json=credentials, headers=BROWSER_HEADERS).status_code == 404
    app.dependency_overrides[get_settings] = lambda: Settings(demo_signup=True)
    assert client.post("/api/v1/signup", json={**credentials, "role": "writer"},
                       headers=BROWSER_HEADERS).status_code == 422
    assert client.post("/api/v1/signup", json=credentials).status_code == 403
    assert client.post("/api/v1/signup", json=credentials, headers=BROWSER_HEADERS).status_code == 201
    assert client.post("/api/v1/signup", json=credentials, headers=BROWSER_HEADERS).status_code == 409
    assert client.post("/api/v1/login", json=credentials, headers=BROWSER_HEADERS).json()["data"]["role"] == "reader"
    assert client.post("/api/v1/vendors", json={"name": "Denied"},
                       headers=BROWSER_HEADERS).status_code == 403
