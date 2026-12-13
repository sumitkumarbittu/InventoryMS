"""Database dependency shared by operational routes."""

from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import Engine

from backend.app.settings import get_settings
from backend.db.engine import make_engine


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    if settings.runtime_database_url is None and settings.database_url is None:
        raise HTTPException(503, "Database is not configured")
    return make_engine(settings)
