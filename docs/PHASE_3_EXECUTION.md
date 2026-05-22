# Phase 3 Execution Checklist

## Branch

`feature/product-rebuild-phase-2-planner-boundary` (continued)

## Goal

First real backend product workflow: project → qualification → upload → planner run → poll → artifacts.

## Done When

- [x] Models: `floorplan_uploads`, `planner_runs`, `artifacts`
- [x] Migration `20260522_0002`
- [x] Local storage adapter
- [x] Project / upload / planner-run / event routes
- [x] `pytest` in `apps/api` (fake planner in tests)
- [x] Streamlit MVP untouched

## Commands

```bash
cd apps/api
alembic upgrade head
uvicorn app.main:app --reload
pytest
```
