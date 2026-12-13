"""Identify explicit local PostgreSQL endpoints."""

from sqlalchemy.engine import URL


def is_local_postgres(url: URL) -> bool:
    query = url.normalized_query
    if "hostaddr" in query:
        return False
    if "host" in query:
        hosts = query["host"]
        return len(hosts) == 1 and hosts[0].startswith("/") and "," not in hosts[0]
    return url.host in {"localhost", "127.0.0.1", "::1"}
