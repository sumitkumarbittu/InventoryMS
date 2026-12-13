"""Record the authenticated actor in the same transaction as an inventory mutation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from backend.app.auth import Principal


def record_change(connection: Connection, actor: Principal, action: str,
                  resource_id: int | None = None) -> None:
    connection.execute(text("""
        INSERT INTO ims.audit_events (user_id, actor_subject, action, resource_id)
        VALUES (:user_id, :subject, :action, :resource_id)
    """), {"user_id": actor.user_id, "subject": actor.subject,
           "action": action, "resource_id": resource_id})
