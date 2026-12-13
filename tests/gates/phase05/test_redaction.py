"""Credentials cannot escape via security-tool diagnostic boundaries."""

import io
from contextlib import redirect_stderr

import pytest

from scripts.security.redaction import redact_text, run_guarded


def test_connection_exception_and_bearer_redaction() -> None:
    secret = "synthetic-admin-password-123456"
    url = f"postgresql+psycopg://postgres:{secret}@db.example.invalid/postgres"
    message = f"connection failed: {url}; password={secret}; Authorization: Bearer {secret}"
    cleaned = redact_text(message, environment={"IMS_DATABASE_URL": url})
    assert secret not in cleaned
    assert url not in cleaned
    assert "connection failed: [REDACTED]" in cleaned
    assert redact_text(url, environment={}) == "[REDACTED_POSTGRES_URL]/postgres"


def test_guarded_cli_suppresses_driver_exception() -> None:
    error = io.StringIO()
    def failure() -> None:
        raise RuntimeError("postgresql://postgres:synthetic-secret@example.invalid/postgres")
    with redirect_stderr(error), pytest.raises(SystemExit) as exit_info:
        run_guarded(failure)
    assert exit_info.value.code == 1
    assert "synthetic-secret" not in error.getvalue()
    assert "operation failed" in error.getvalue()
