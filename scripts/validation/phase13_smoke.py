"""External HTTPS sign-in and read smoke. Prints HTTP status only."""

from __future__ import annotations

import argparse
import os
import sys
from urllib.parse import urlsplit

import httpx


def validate_origin(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Smoke target must be an HTTPS origin without credentials")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ValueError("Smoke target must not contain a path, query or fragment")
    return value.rstrip("/")


def run(origin: str, user_id: str, password: str) -> list[tuple[str, int]]:
    checks: list[tuple[str, int]] = []
    with httpx.Client(base_url=origin, timeout=15, headers={"X-IMS-Request": "workspace"}) as client:
        for path in ("/", "/api/v1/health", "/api/v1/ready"):
            response = client.get(path)
            if response.status_code != 200 or not response.content:
                raise RuntimeError(f"Smoke failed at {path}: HTTP {response.status_code}")
            if path == "/api/v1/ready" and response.json().get("database") != "connected":
                raise RuntimeError("Readiness did not confirm database connection")
            checks.append((path, response.status_code))
        unauthenticated = client.get("/api/v1/session")
        if unauthenticated.status_code != 401:
            raise RuntimeError("Unauthenticated workspace request was not denied")
        checks.append(("unauthenticated request denied", unauthenticated.status_code))
        login = client.post("/api/v1/login", json={"user_id": user_id, "password": password})
        if login.status_code != 200 or login.json().get("data", {}).get("role") != "reader":
            raise RuntimeError("Smoke sign-in did not establish a reader session")
        checks.append(("/api/v1/login", login.status_code))
        try:
            for path in ("/api/v1/session", "/api/v1/analytics/dashboard",
                         "/api/v1/datasets", "/api/v1/research"):
                response = client.get(path)
                if response.status_code != 200 or response.json().get("success") is not True:
                    raise RuntimeError(f"Authenticated smoke failed at {path}: HTTP {response.status_code}")
                checks.append((path, response.status_code))
        finally:
            logout = client.post("/api/v1/logout")
            if logout.status_code != 200:
                raise RuntimeError("Smoke logout failed")
        checks.append(("/api/v1/logout", logout.status_code))
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    args = parser.parse_args()
    try:
        origin = validate_origin(args.base_url)
        user_id = os.environ.get("IMS_SMOKE_READER_ID")
        password = os.environ.get("IMS_SMOKE_READER_PASSWORD")
        if not user_id or not password:
            raise ValueError("Set the reader ID and password in the private operator environment")
        checks = run(origin, user_id, password)
    except (ValueError, RuntimeError, httpx.HTTPError, OSError) as error:
        # Errors can contain a URL supplied by a caller, so never print exception details.
        print(f"G13 external smoke: FAIL ({type(error).__name__})", file=sys.stderr)
        return 1
    for name, status in checks:
        print(f"{name}: HTTP {status}")
    print("G13 external sign-in and read smoke: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
