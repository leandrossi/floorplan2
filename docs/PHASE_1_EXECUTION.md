# Phase 1 Execution Checklist

## Goal

Create the backend foundation for the product rebuild without touching the existing Streamlit MVP or planner behavior.

Phase 1 only establishes:

- `apps/api` FastAPI skeleton.
- API settings/config.
- SQLAlchemy base/session.
- Alembic migration setup.
- Foundational models.
- `/health` endpoint.
- API test scaffolding.

## Branch

Use:

```bash
feature/product-rebuild-phase-1-api-foundation
```

## Strict Scope

In scope:

- `apps/api`.
- API dependency file.
- API tests.
- Alembic setup.
- Foundational database models.
- Documentation needed to run Phase 1.

Out of scope:

- Planner extraction.
- Frontend/Next.js.
- Payment.
- Email.
- Product catalog.
- Object storage.
- Streamlit refactor.

## Tickets

### P1-T01: Create `apps/api` Skeleton

Goal: add the FastAPI app folder structure.

OK test:

- `apps/api/app/main.py` imports successfully.
- Existing Streamlit files are untouched.

### P1-T02: Add Backend Dependency File

Goal: define minimal API dependencies for FastAPI, SQLAlchemy, Alembic, Postgres, and tests.

OK test:

- Dependencies install without changing the root MVP `requirements.txt`.

### P1-T03: Add API Settings Module

Goal: centralize API configuration in `apps/api/app/config.py`.

OK test:

- Settings load `APP_ENV`, `DATABASE_URL`, and CORS defaults.

### P1-T04: Add FastAPI App

Goal: create a bootable backend app.

OK test:

- Importing `app.main:app` succeeds without requiring a database connection.

### P1-T05: Add `/health`

Goal: expose a simple health endpoint.

OK test:

- API test receives:

```json
{"status": "ok", "service": "floorplan-api"}
```

### P1-T06: Add SQLAlchemy Base/Session

Goal: create SQLAlchemy base, engine, session factory, and DB dependency.

OK test:

- DB module imports.
- Session factory can be created from a test database URL.

### P1-T07: Add Foundational Models

Goal: add initial SQLAlchemy models:

- `users`
- `customers`
- `properties`
- `projects`
- `events`

OK test:

- SQLAlchemy metadata contains all five tables.

### P1-T08: Configure Alembic

Goal: configure Alembic in `apps/api`.

OK test:

- Alembic can import model metadata.
- `alembic current` runs.

### P1-T09: Create First Migration

Goal: create migration for foundational tables.

OK test:

- `alembic upgrade head` creates the Phase 1 tables.

### P1-T10: Add API Test Setup

Goal: add pytest setup for the API.

OK test:

- `pytest apps/api` runs.
- `test_health.py` passes.

### P1-T11: Add Developer Commands

Goal: document API run, test, and migration commands.

OK test:

- A developer can run:

```bash
cd apps/api
uvicorn app.main:app --reload
pytest
alembic upgrade head
```

### P1-T12: Phase 1 Guard Check

Goal: verify Phase 1 stayed focused.

OK test:

- No planner extraction.
- No frontend work.
- No payment/email work.
- No Streamlit refactor.

## Definition Of Done

Phase 1 is done when:

- API app boots.
- `/health` passes.
- SQLAlchemy DB module exists.
- Alembic is configured.
- First migration runs against local Postgres.
- API tests pass.
- Existing Streamlit MVP remains untouched.

## Recommended First Commit Boundary

Commit after all Phase 1 tickets pass.

Commit intent:

```text
Add API foundation for product rebuild
```
