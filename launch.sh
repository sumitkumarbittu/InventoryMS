#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:/Applications/Docker.app/Contents/Resources/bin"
env_file=.inventoryms.env

fail() {
    printf '%s\n' "$1" >&2
    exit 1
}

action="${1:-start}"
if [[ "$#" -gt 1 ]]; then
    fail 'Usage: ./launch.sh [start|stop|status|credentials]'
fi
case "$action" in
    credentials)
        [[ -s "$env_file" ]] || fail 'Run ./launch.sh first to create the local account.'
        printf 'User ID: inventory-admin\n'
        sed -n 's/^IMS_LOCAL_WRITER_PASSWORD=/Password: /p' "$env_file"
        exit 0
        ;;
    start|stop|status) ;;
    *) fail 'Usage: ./launch.sh [start|stop|status|credentials]' ;;
esac

command -v docker >/dev/null 2>&1 || fail 'Docker is required. Install Docker Desktop, or Docker Engine with the Compose plugin on Linux. See docs/INSTALLATION.md.'
docker compose version >/dev/null 2>&1 || fail 'Docker Compose is required. Update Docker Desktop or install the Docker Compose plugin.'
docker info >/dev/null 2>&1 || fail 'Docker is stopped or inaccessible. Open Docker Desktop and wait for the engine to start. On Linux, start Docker Engine and check that your user can access it.'

if [[ "$action" == start && ! -e "$env_file" ]]; then
    random_hex() {
        od -An -v -N "$1" -tx1 /dev/urandom | tr -d '[:space:]'
    }

    temp_file=$(umask 077; mktemp "${env_file}.tmp.XXXXXX")
    trap 'rm -f -- "$temp_file"' EXIT
    project_id=$(random_hex 6)
    admin_password=$(random_hex 32)
    runtime_password=$(random_hex 32)
    writer_password=$(random_hex 16)
    printf 'COMPOSE_PROJECT_NAME=inventoryms-%s\nIMS_LOCAL_DB_ADMIN_PASSWORD=%s\nIMS_LOCAL_DB_RUNTIME_PASSWORD=%s\nIMS_LOCAL_WRITER_PASSWORD=%s\n' \
        "$project_id" "$admin_password" "$runtime_password" "$writer_password" > "$temp_file"
    # Publish a complete file without replacing one written by a concurrent launch.
    if ! ln "$temp_file" "$env_file" 2>/dev/null && [[ ! -s "$env_file" ]]; then
        fail "Could not create $env_file. Check write access to this checkout."
    fi
fi

[[ -s "$env_file" ]] || fail 'Run ./launch.sh first to create the local stack.'
# Use only the credentials and project name generated for this checkout.
unset COMPOSE_PROJECT_NAME IMS_LOCAL_DB_ADMIN_PASSWORD IMS_LOCAL_DB_RUNTIME_PASSWORD IMS_LOCAL_WRITER_PASSWORD
compose=(docker compose --file compose.yaml --env-file "$env_file")
case "$action" in
    stop) exec "${compose[@]}" down ;;
    status) exec "${compose[@]}" ps --all ;;
esac

port="${IMS_LOCAL_PORT:-8080}"
if [[ ! "$port" =~ ^[1-9][0-9]{0,4}$ ]] || (( port > 65535 )); then
    fail 'IMS_LOCAL_PORT must be an integer from 1 through 65535.'
fi
export IMS_LOCAL_PORT="$port"

mkdir -p datasets
printf 'Starting InventoryMS. The first build downloads images and dependencies.\n'
if ! "${compose[@]}" up --build --wait --wait-timeout 180; then
    printf '\nInventoryMS could not start. Check Docker and the build output above.\n' >&2
    printf 'If port %s is in use, try IMS_LOCAL_PORT=8081 ./launch.sh.\n' "$port" >&2
    printf 'For service status, run ./launch.sh status. See docs/INSTALLATION.md for logs.\n' >&2
    exit 1
fi

url="http://127.0.0.1:$port"
printf '\nInventoryMS is ready at %s\n' "$url"
printf 'Sign in as inventory-admin. To view your generated password, run ./launch.sh credentials.\n'

if [[ "${IMS_NO_BROWSER:-0}" != 1 ]]; then
    case "$(uname -s)" in
        Darwin) open "$url" || true ;;
        Linux)
            if [[ -n "${WSL_DISTRO_NAME:-}" ]] && command -v explorer.exe >/dev/null 2>&1; then
                explorer.exe "$url" || true
            elif command -v xdg-open >/dev/null 2>&1 && [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
                xdg-open "$url" || true
            fi
            ;;
    esac
fi
