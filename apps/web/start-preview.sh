#!/bin/sh
set -eu

API_PID=""

shutdown() {
  if [ -n "$API_PID" ]; then
    kill "$API_PID" 2>/dev/null || true
    wait "$API_PID" 2>/dev/null || true
  fi
}

trap shutdown EXIT INT TERM

uvicorn app.main:app --app-dir /app/apps/api --host 127.0.0.1 --port 8000 &
API_PID=$!

exec npm run start
