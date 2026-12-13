"""Exact-ID cloud fixture cleanup contract, exercised on disposable PostgreSQL."""

import hashlib

import psycopg
import pytest
from sqlalchemy import Engine

from scripts.validation.phase12_cloud_write_benchmark import cleanup, counts
from tests.gates.phase03.test_operations import engine  # noqa: F401


def test_cleanup_rejects_wrong_ids_and_preserves_unrelated_rows(
    engine: Engine, tmp_path,  # noqa: F811
) -> None:
    dsn = engine.url.set(drivername="postgresql").render_as_string(hide_password=False)
    prefix = "g12-perf-local-test-"
    users: list[int] = []
    tokens: list[int] = []
    vendors: list[int] = []
    with psycopg.connect(dsn) as connection:
        unrelated_user = connection.execute(
            "INSERT INTO ims.app_users (subject, role) VALUES ('unrelated-reader', 'reader') "
            "RETURNING user_id"
        ).fetchone()[0]
        unrelated_vendor = connection.execute(
            "INSERT INTO ims.vendors (name) VALUES ('Unrelated supplier') "
            "RETURNING vendor_id"
        ).fetchone()[0]
        baseline = counts(connection)
        for index in range(10):
            subject = f"{prefix}{index}"
            user = connection.execute(
                "INSERT INTO ims.app_users (subject, role) VALUES (%s, 'writer') "
                "RETURNING user_id", (subject,)).fetchone()[0]
            token = connection.execute(
                "INSERT INTO ims.access_tokens (user_id, token_hash, expires_at) "
                "VALUES (%s, %s, now() + interval '1 hour') RETURNING token_id",
                (user, hashlib.sha256(subject.encode()).digest())).fetchone()[0]
            vendor = connection.execute(
                "INSERT INTO ims.vendors (name) VALUES (%s) RETURNING vendor_id",
                (subject,)).fetchone()[0]
            connection.execute(
                "INSERT INTO ims.audit_events (user_id, actor_subject, action, resource_id) "
                "VALUES (%s, %s, 'vendor.create', %s)", (user, subject, vendor))
            users.append(user)
            tokens.append(token)
            vendors.append(vendor)
    wrong_vendors = [*vendors[:-1], 999999999]
    with pytest.raises(RuntimeError, match="identity mismatch"):
        cleanup(dsn, prefix, users, tokens, wrong_vendors, baseline, tmp_path)
    with psycopg.connect(dsn) as connection:
        assert connection.execute("SELECT count(*) FROM ims.vendors").fetchone()[0] == 11
        assert connection.execute("SELECT count(*) FROM ims.audit_events").fetchone()[0] == 10
    outcome = cleanup(dsn, prefix, users, tokens, vendors, baseline, tmp_path)
    assert outcome["residual_prefixed_rows"] == 0
    assert outcome["after_counts"] == baseline
    with psycopg.connect(dsn) as connection:
        assert connection.execute("SELECT user_id FROM ims.app_users").fetchall() == [(unrelated_user,)]
        assert connection.execute("SELECT vendor_id FROM ims.vendors").fetchall() == [(unrelated_vendor,)]
