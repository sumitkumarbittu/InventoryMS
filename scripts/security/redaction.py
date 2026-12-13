"""Redact credentials before diagnostic text leaves local security tooling."""

import os
import re
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

SECRET_NAME = re.compile(r"SECRET|TOKEN|PASSWORD|API_KEY|DATABASE_URL|DSN|PRIVATE_KEY", re.IGNORECASE)
POSTGRES_URL = re.compile(r"postgres(?:ql)?(?:\+\w+)?://[^\s/'\"<>]+", re.IGNORECASE)
AUTH_HEADER = re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)\S+")
ASSIGNMENT = re.compile(r"(?i)\b((?:PGPASSWORD|PASSWORD|TOKEN|API_KEY|SECRET)\s*[:=]\s*)[^\s,;]+")


def _secrets_from(values: Mapping[str, str]) -> set[str]:
    secrets: set[str] = set()
    for name, value in values.items():
        if not SECRET_NAME.search(name) or len(value) < 5:
            continue
        secrets.add(value)
        if "postgres" in value.lower() and "://" in value:
            try:
                password = urlsplit(value).password
            except ValueError:
                password = None
            if password:
                secrets.add(password)
                secrets.add(unquote(password))
    return secrets


def _local_secret_files(root: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    for path in (root / "backend/sandbox.env", root / "backend/runtime.env"):
        if not path.is_file():
            continue
        try:
            for line in path.read_text().splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    name, value = line.split("=", 1)
                    found[name] = value
        except OSError:
            continue
    return found


def redact_text(value: str, *, environment: Mapping[str, str] | None = None,
                root: Path | None = None) -> str:
    """Remove known secrets and credential-shaped strings without logging inputs."""
    environment = os.environ if environment is None else environment
    secrets = _secrets_from(environment)
    if root is not None:
        secrets.update(_secrets_from(_local_secret_files(root)))
    for secret in sorted(secrets, key=len, reverse=True):
        if secret:
            value = value.replace(secret, "[REDACTED]")
    value = POSTGRES_URL.sub("[REDACTED_POSTGRES_URL]", value)
    value = AUTH_HEADER.sub(r"\1[REDACTED]", value)
    return ASSIGNMENT.sub(r"\1[REDACTED]", value)


def run_guarded(action: Callable[[], Any]) -> None:
    """A CLI failure must not print a driver exception containing a DSN."""
    try:
        action()
    except Exception as exc:  # noqa: BLE001 - the CLI boundary must suppress driver failures
        print(f"{type(exc).__name__}: operation failed; check local configuration and permissions", file=sys.stderr)
        raise SystemExit(1) from None
