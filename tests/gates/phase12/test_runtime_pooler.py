"""Production role selection remains least privilege on the session pooler."""

import pytest

from backend.app.settings import Settings
from backend.db.engine import make_engine


def test_production_accepts_only_runtime_pooler_role() -> None:
    ref = "abzyawwkisoypuwmdauj"
    host = "aws-1-ap-south-1.pooler.supabase.com"
    settings = Settings(environment="production", secret_key="test-only",
                        runtime_database_url=f"postgresql+psycopg://ims_runtime.{ref}:test@{host}:5432/postgres")
    engine = make_engine(settings)
    try:
        assert engine.url.username == f"ims_runtime.{ref}"
        assert engine.pool.size() == 3
        assert engine.pool._max_overflow == 0
    finally:
        engine.dispose()
    for username, forbidden_host in ((f"postgres.{ref}", host),
                                     (f"ims_runtime.{ref}", "other.example")):
        bad = Settings(environment="production", secret_key="test-only",
                       runtime_database_url=f"postgresql+psycopg://{username}:test@{forbidden_host}:5432/postgres")
        with pytest.raises(ValueError, match="ims_runtime"):
            make_engine(bad)
