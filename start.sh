#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
if [[ ! -x .venv/bin/uvicorn ]]; then
    echo "Install the locked backend dependencies into .venv first" >&2
    exit 1
fi

uvicorn_args=(backend.app.main:app --host "${HOST:-127.0.0.1}" --port "${PORT:-8000}")
if [[ "${IMS_ENVIRONMENT:-development}" == development &&
      -z "${IMS_RUNTIME_DATABASE_URL:-}${IMS_DATABASE_URL:-}" &&
      -f backend/local.env ]]; then
    uvicorn_args+=(--env-file backend/local.env)
fi
exec .venv/bin/uvicorn "${uvicorn_args[@]}"
