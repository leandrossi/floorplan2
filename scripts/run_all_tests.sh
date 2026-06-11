#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

RUN_E2E=0
RUN_BUILD=0
SKIP_ACALA=0

usage() {
  cat <<'EOF'
Usage: scripts/run_all_tests.sh [options]

Runs the full local test matrix for floorplan2.

Options:
  --e2e         Also run Playwright browser smoke tests
  --build       Also run Next.js production build
  --skip-acala  Skip vendor/acala_engine tests
  -h, --help    Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --e2e) RUN_E2E=1 ;;
    --build) RUN_BUILD=1 ;;
    --skip-acala) SKIP_ACALA=1 ;;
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
  shift
done

step() {
  printf '\n==> %s\n' "$1"
}

resolve_python() {
  if [[ -x "$ROOT/.venv/bin/python" ]]; then
    echo "$ROOT/.venv/bin/python"
    return
  fi
  if [[ -x "$ROOT/apps/api/.venv/bin/python" ]]; then
    echo "$ROOT/apps/api/.venv/bin/python"
    return
  fi
  command -v python3
}

PYTHON="$(resolve_python)"
export PYTHONPATH="$ROOT/src:$ROOT/packages/planner:$ROOT/vendor/acala_engine/src"

step "API tests (apps/api)"
(
  cd "$ROOT/apps/api"
  if [[ -x .venv/bin/python ]]; then
    .venv/bin/python -m pytest tests/ -q
  else
    "$PYTHON" -m pytest tests/ -q
  fi
)

step "Planner wrapper tests (tests/planner)"
"$PYTHON" -m pytest tests/planner -q

step "Detection/grid tests (tests/)"
"$PYTHON" -m pytest tests/ -q

if [[ "$SKIP_ACALA" -eq 0 ]]; then
  step "Acala engine tests (vendor/acala_engine)"
  "$PYTHON" -m pytest vendor/acala_engine/tests/ -q
fi

step "Web unit tests (apps/web)"
(
  cd "$ROOT/apps/web"
  npm test
)

step "Web typecheck (apps/web)"
(
  cd "$ROOT/apps/web"
  npm run typecheck
)

if [[ "$RUN_BUILD" -eq 1 ]]; then
  step "Web production build (apps/web)"
  (
    cd "$ROOT/apps/web"
    npm run build
  )
fi

if [[ "$RUN_E2E" -eq 1 ]]; then
  step "Playwright smoke (apps/web)"
  (
    cd "$ROOT/apps/web"
    CI=1 PLAYWRIGHT_PORT="${PLAYWRIGHT_PORT:-3107}" npm run test:smoke:room-naming
  )
fi

step "All selected checks passed"
