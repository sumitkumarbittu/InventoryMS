"""Conservative capacity checks for a future Supabase Free import path."""
from sqlalchemy import Connection, text

WARN_BYTES = 300 * 1_000_000
REFUSE_BYTES = 400 * 1_000_000


def database_bytes(connection: Connection) -> int:
    return int(connection.execute(text("SELECT pg_database_size(current_database())")).scalar_one())


def import_budget_status(current_bytes: int, projected_extra_bytes: int = 0) -> str:
    if current_bytes < 0 or projected_extra_bytes < 0:
        raise ValueError("Sizes cannot be negative")
    projected = current_bytes + projected_extra_bytes
    if projected >= REFUSE_BYTES:
        return "refuse"
    if projected >= WARN_BYTES:
        return "warn"
    return "ok"
