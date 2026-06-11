#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

ENV_FILE="${ENV_FILE:-.env.cloud}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.cloud.yml}"
API_URL="${API_URL:-http://127.0.0.1:${API_PUBLIC_PORT:-8000}}"
WEB_URL="${WEB_URL:-http://127.0.0.1:${WEB_PUBLIC_PORT:-3000}}"
TIMEOUT_SECONDS="${TIMEOUT_SECONDS:-180}"

usage() {
  cat <<'EOF'
Usage: scripts/smoke_cloud.sh [options]

Smoke test a docker-compose.cloud deployment (local or remote host).

Options:
  --env-file PATH   Env file passed to docker compose (default: .env.cloud)
  --api-url URL     API base without /api suffix (default: http://127.0.0.1:8000)
  --web-url URL     Web app URL (default: http://127.0.0.1:3000)
  --no-compose      Skip docker compose up; only hit health endpoints
  -h, --help        Show this help

Examples:
  scripts/smoke_cloud.sh
  API_URL=https://api.example.com WEB_URL=https://app.example.com scripts/smoke_cloud.sh --no-compose
EOF
}

RUN_COMPOSE=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    --env-file)
      ENV_FILE="$2"
      shift 2
      ;;
    --api-url)
      API_URL="$2"
      shift 2
      ;;
    --web-url)
      WEB_URL="$2"
      shift 2
      ;;
    --no-compose)
      RUN_COMPOSE=0
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

step() {
  printf '\n==> %s\n' "$1"
}

wait_for_url() {
  local url="$1"
  local label="$2"
  local deadline=$((SECONDS + TIMEOUT_SECONDS))

  while (( SECONDS < deadline )); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      echo "$label is up: $url"
      return 0
    fi
    sleep 2
  done

  echo "Timed out waiting for $label at $url" >&2
  return 1
}

if [[ "$RUN_COMPOSE" -eq 1 ]]; then
  if [[ ! -f "$ENV_FILE" ]]; then
    echo "Missing env file: $ENV_FILE" >&2
    echo "Copy deploy/cloud.env.example and fill secrets before running." >&2
    exit 1
  fi

  step "Building and starting cloud stack ($COMPOSE_FILE)"
  docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" up -d --build
fi

step "API health"
wait_for_url "${API_URL%/}/health" "API"
curl -fsS "${API_URL%/}/health" | grep -q '"status":"ok"'

step "Web home"
wait_for_url "$WEB_URL" "Web"
curl -fsS "$WEB_URL" | grep -qi "<!DOCTYPE html"

step "Customer entry route"
wait_for_url "${WEB_URL%/}/cliente-final" "Customer wizard"
curl -fsS "${WEB_URL%/}/cliente-final" | grep -qi "cliente"

step "Admin login route"
wait_for_url "${WEB_URL%/}/admin/login" "Admin login"
curl -fsS "${WEB_URL%/}/admin/login" | grep -qi "admin"

step "Cloud smoke passed"
