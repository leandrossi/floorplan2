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

## Scope

Phase 1 includes only:

- FastAPI skeleton and `/health`
- Settings, SQLAlchemy base/session
- Foundational models: `users`, `customers`, `properties`, `projects`, `events`
- Alembic and first migration

Streamlit MVP and planner code are unchanged.
