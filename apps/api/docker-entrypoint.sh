#!/usr/bin/env sh
set -eu

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  attempts="${MIGRATION_ATTEMPTS:-20}"
  retry_seconds="${MIGRATION_RETRY_SECONDS:-3}"
  attempt=1

  while ! alembic upgrade head; do
    if [ "$attempt" -ge "$attempts" ]; then
      echo "Database migrations failed after ${attempts} attempts." >&2
      exit 1
    fi

    attempt=$((attempt + 1))
    echo "Database is not ready; retrying migrations in ${retry_seconds}s (${attempt}/${attempts})." >&2
    sleep "$retry_seconds"
  done
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
