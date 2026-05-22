# Phase 2 Execution Checklist

## Goal

Create a backend-safe planner boundary while preserving the existing Streamlit MVP.

## Branch

`feature/product-rebuild-phase-2-planner-boundary`

## Strict Scope

In scope:

- `packages/planner`
- `tests/planner`
- `scripts/run_planner_flow.py`
- `apps/api/app/services/planner_orchestrator.py` (stub only)

Out of scope:

- Streamlit refactor
- API upload/project routes (Phase 3)
- Payment, email, catalog, object storage

## Developer Commands

```bash
# Planner tests (uses repo root venv + src on PYTHONPATH)
PYTHONPATH=src:packages/planner:vendor/acala_engine/src pytest tests/planner

# Smoke script (fixture mode)
PYTHONPATH=src:packages/planner:vendor/acala_engine/src \
  python scripts/run_planner_flow.py \
  --review-bundle workspaces/<session>/review/review_bundle.json

# API tests (includes orchestrator stub)
cd apps/api && pytest
```

## Tickets

- P2-T01: `packages/planner` skeleton
- P2-T02: planner contracts
- P2-T03: planner errors
- P2-T04: workspace wrapper
- P2-T05: artifact wrapper
- P2-T06–T11: processing/review/risk/proposal/kit wrappers
- P2-T12: `scripts/run_planner_flow.py`
- P2-T13: `tests/planner`
- P2-T14: API `PlannerOrchestrator` stub
- P2-T15: phase guard (Streamlit untouched)
