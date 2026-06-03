# Floorplan API

Backend foundation for the product rebuild (Phase 1).

## Setup

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copy environment variables as needed (repo root `.env` is ignored by git):

```bash
export APP_ENV=development
export DATABASE_URL=postgresql+psycopg://floorplan:floorplan@localhost:5432/floorplan
export CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

## Local Database Viewer

From the repo root, start Postgres and Adminer:

```bash
docker compose up -d postgres adminer
```

Adminer opens at `http://localhost:8080`.

Use:

- System: `PostgreSQL`
- Server: `postgres`
- Username: `floorplan`
- Password: `floorplan`
- Database: `floorplan`

Then migrate and optionally seed the demo catalog:

```bash
cd apps/api
alembic upgrade head
cd ../..
python scripts/seed_api_catalog.py --currency EUR
```

## Run API

```bash
cd apps/api
uvicorn app.main:app --reload
```

Health check: `GET http://127.0.0.1:8000/health`

## Tests

From repo root:

```bash
pytest apps/api
```

From `apps/api`:

```bash
pytest
```

## Migrations

```bash
cd apps/api
alembic upgrade head
alembic current
alembic downgrade -1
```

Alembic reads `DATABASE_URL` from the environment via `app.config`.

## Phase 3 API (current branch)

Product workflow endpoints (prefix `/api`):

- `POST /api/projects` — create project
- `GET /api/projects/{project_id}` — resume state
- `PATCH /api/projects/{project_id}/qualification` — save qualification
- `POST /api/projects/{project_id}/floorplan-uploads` — multipart upload
- `POST /api/projects/{project_id}/planner-runs` — start processing (sync in dev)
- `GET /api/planner-runs/{planner_run_id}` — poll run status
- `POST /api/events` — funnel analytics

Env (in addition to Phase 1):

```bash
export LOCAL_STORAGE_ROOT=storage
export APP_WORKSPACES_ROOT=/path/to/workspaces   # optional, for real planner runs
```

Run migration after Phase 1:

```bash
alembic upgrade head
```

## Scope

Phase 1–3 on this branch:

- Phase 1: health, foundational DB models, Alembic
- Phase 2: `packages/planner` wrappers (Streamlit MVP untouched)
- Phase 3: project/upload/planner-run APIs, local storage, artifact persistence

Streamlit MVP and planner algorithms are unchanged.
