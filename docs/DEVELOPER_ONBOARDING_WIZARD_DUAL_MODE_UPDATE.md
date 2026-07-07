# Developer Onboarding — Wizard Dual-Mode Update

> **Commit:** `7909e575` — *Add self-serve wizard assistant and production flows*  
> **Date:** 2026-06-11  
> **Scope:** 225 files, ~26k insertions — largest product-facing release to date  
> **Audience:** new developers joining after this commit

---

## TL;DR

This commit turns the Next.js + FastAPI product from a single anonymous wizard into **two isolated journeys** sharing one codebase:

| Mode | Route prefix | `entry_context` | Assistant | Visual guidance |
|------|--------------|-----------------|-----------|-----------------|
| **Self-serve (B2C)** | `/cliente-final` | `self_serve` | Yes (FAQ + LLM) | Yes |
| **Assisted sales (B2B)** | `/vendedor-alarmas` | `assisted_sales` | No | Yes (subset) |

Both modes run the same `PlanJourney` component with different `expectedEntryContext`. The API enforces isolation via `X-Entry-Context` + role headers.

Legacy `/plan/[projectId]` still exists but redirects to the correct route via `LegacyPlanRedirect`.

---

## What shipped in this commit

### 1. Dual-mode wizard routing

```
/                          → marketing redirect
/cliente-final             → LandingPage (self-serve)
/cliente-final/plan/:id    → PlanJourney(expectedEntryContext="self_serve")
/vendedor-alarmas          → SalesEntryPage (seller login + project list)
/vendedor-alarmas/plan/:id → PlanJourney(expectedEntryContext="assisted_sales")
/plan/:id                  → LegacyPlanRedirect (resolves context)
/admin/assistant           → FAQ/prompt admin UI
```

**Frontend entry points**

| File | Role |
|------|------|
| `apps/web/src/components/journey/PlanJourney.tsx` | Main wizard (~3k lines); all steps |
| `apps/web/src/components/journey/SalesEntryPage.tsx` | Seller hub: local auth, list/create assisted projects |
| `apps/web/src/components/journey/LegacyPlanRedirect.tsx` | Back-compat URL resolver |
| `apps/web/src/lib/flow.ts` | Canonical step list + `stepForProject()` state machine |
| `apps/web/src/lib/api.ts` | API client; injects `X-Entry-Context` and sales actor headers |
| `apps/web/src/lib/salesAuth.ts` | Sales actor in `localStorage` |

**Journey steps** (see `journeySteps` in `flow.ts`):

```
qualification → upload → plan-validation → room-naming → main-entry
→ alarm-panel-location → risk → proposals → price → checkout → confirmation
```

`electric-board` is a legacy alias mapped to `alarm-panel-location`.

### 2. Access control model (API)

New auth primitives in `apps/api/app/deps.py`:

```python
ActorRole = Literal["customer", "sales", "supervisor", "admin"]
EntryContext = Literal["self_serve", "assisted_sales"]
```

**Headers**

| Header | Used by | Purpose |
|--------|---------|---------|
| `X-Entry-Context` | Wizard routes | Must match `project.entry_context` |
| `X-Actor-Role` + `X-Actor-Email` | Sales routes | Identifies seller (demo auth) |
| `X-Admin-Token` | Admin routes | Static token (`ADMIN_API_TOKEN`) |

**Rules** (`ensure_project_context_access`):

- `self_serve` projects: open to anonymous callers **only** with `X-Entry-Context: self_serve`
- `assisted_sales` projects: require `X-Actor-Role: sales` (or admin/supervisor override)
- Public `POST /api/projects` **only** creates `self_serve` projects
- Assisted projects created via `POST /api/sales/projects`

Reference tests: `apps/api/tests/test_role_access.py`

### 3. Wizard chat assistant (self-serve only)

End-to-end path:

```
AssistantWidget (web)
  → POST /api/projects/{id}/assistant/messages
  → AssistantService.chat()
      1. Exact FAQ match (DB seed from assistant_faq_seed.yaml)
      2. Price question without snapshot → fallback text
      3. OpenAI structured JSON (can_answer + answer)
      4. LLM refusal → fallback_idk text
```

**Key files**

| Layer | Path |
|-------|------|
| Router | `apps/api/app/routers/assistant.py` |
| Service | `apps/api/app/services/assistant_service.py` |
| LLM adapter | `apps/api/app/adapters/llm/openai.py` |
| Admin CRUD | `apps/api/app/routers/assistant_admin.py` |
| FAQ seed | `apps/api/app/data/assistant_faq_seed.yaml` |
| Widget | `apps/web/src/components/assistant/AssistantWidget.tsx` |

**Env vars** (see `apps/api/app/config.py`):

```bash
OPENAI_API_KEY=...              # required for LLM answers (FAQ still works without)
ASSISTANT_MODEL=gpt-4o-mini
ASSISTANT_ENABLED=true
ASSISTANT_RATE_LIMIT_PER_HOUR=20
ASSISTANT_CONFIG_CACHE_SECONDS=60
```

Assistant builds **authorized context** from live project state: review validation, markers, proposals, price snapshot, step-specific FAQ entries. It does **not** expose raw matrices or PII beyond what's already on screen.

### 4. Visual guidance system

In-product help with SVG motion, GIF loops, and reduced-motion fallbacks.

| Path | Role |
|------|------|
| `apps/web/src/components/journey/visual-guidance/` | Controller, modal, drawer, players |
| `manifest.ts` | Per-step, per-locale, per-entry-context asset registry |
| `apps/web/public/visual-guidance/` | Runtime assets |
| `docs/motion-prototypes/` | Design source files |

Integrated in `PlanJourney` via `VisualGuidanceController`. Analytics events go through `api.trackEvent()`.

Spec docs: `docs/VISUAL_GUIDANCE_DUAL_MODE_WIZARD_UX_PLAN.md`, `docs/WIZARD_MOTION_MODAL_PRESENTATION.md`

### 5. Review persistence expansion

Migration `20260608_0006` adds to `reviews`:

- `room_names_json`
- `alarm_panel_location_json` (replaces implicit `electric_board_json` for new flows)
- `alarm_panel_criteria_json`

`ReviewService` now:

- Autosaves granular `current_step` (`room-naming`, `main-entry`, `alarm-panel-location`, …)
- Clears suggested markers during drawn floorplan editing (`pipeline_version == "drawn"` + `stage == "plan-validation"`)
- Validates per-step visibility for assistant context

### 6. Drawn floorplan API

Users can draw a plan instead of uploading.

| Endpoint | Action |
|----------|--------|
| `POST /api/projects/{id}/drawn-floorplan` | Create blank canvas |
| `PUT /api/projects/{id}/drawn-floorplan/grid` | Save struct grid |

Service: `apps/api/app/services/drawn_floorplan_service.py`  
Core logic: `src/drawn_floorplan.py`

### 7. Sales API

Router: `apps/api/app/routers/sales.py` (requires `sales` role)

| Endpoint | Action |
|----------|--------|
| `GET /api/sales/projects` | List assisted projects |
| `POST /api/sales/projects` | Create assisted project + customer |
| `GET /api/sales/projects/{id}` | Project detail |
| `POST /api/sales/projects/{id}/checkout-link` | Generate checkout link for customer |

### 8. Admin matrix correction + price revision

- `AdminMatrixCorrectionService` — post-order matrix edits with re-validation pipeline
- Migration `20260610_0007` — order price revision columns (`price_revision_status`, `revised_total_cents`, FKs to active proposal/snapshot)
- UI: `AdminMatrixEditor.tsx`, extended `AdminPages.tsx`

### 9. CI / smoke infrastructure

| Asset | Purpose |
|-------|---------|
| `.github/workflows/test.yml` | API + web unit + Playwright smoke on PR |
| `scripts/run_all_tests.sh` | Local full test runner |
| `scripts/smoke_cloud.sh` / `smoke_live_stack.py` | Deployed stack verification |
| `apps/web/e2e/room-naming.spec.ts` | Playwright room-naming flow |
| `apps/web/playwright.config.ts` | E2E config |

---

## Architecture diagram

```mermaid
flowchart TB
    subgraph Web["apps/web"]
        LP[LandingPage /cliente-final]
        SEP[SalesEntryPage /vendedor-alarmas]
        PJ[PlanJourney]
        AW[AssistantWidget]
        VG[VisualGuidanceController]
        API_CLIENT[api.ts]
    end

    subgraph API["apps/api"]
        DEPS[deps.py access control]
        PROJ[projects router]
        SALES[sales router]
        ASST[assistant router]
        REV[review router]
        DRAWN[drawn router]
    end

    subgraph Data
        PG[(PostgreSQL)]
        S3[local/S3 artifacts]
    end

    LP --> API_CLIENT
    SEP --> API_CLIENT
    PJ --> API_CLIENT
    AW --> API_CLIENT
    VG --> API_CLIENT

    API_CLIENT -->|X-Entry-Context| DEPS
    API_CLIENT -->|X-Actor-* sales only| DEPS

    DEPS --> PROJ & SALES & ASST & REV & DRAWN
    PROJ & REV & DRAWN --> PG
    REV & DRAWN --> S3
    ASST -->|OpenAI| LLM[OpenAI API]
```

---

## Database migrations (run in order)

```bash
cd apps/api
alembic upgrade head
```

| Revision | What |
|----------|------|
| `20260608_0006` | Review: room names, alarm panel location, criteria JSON |
| `20260610_0007` | Orders: price revision + active proposal/snapshot FKs |
| `20260611_0008` | `assistant_prompts`, `assistant_faq_entries` tables |

FAQ rows are seeded on first assistant request if no active prompt exists (`assistant_seed.py`).

---

## Local development quick start

### API

```bash
cd apps/api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Postgres (from repo root)
docker compose up -d

export DATABASE_URL=postgresql+psycopg://floorplan:floorplan@localhost:5432/floorplan
export OPENAI_API_KEY=sk-...        # optional; FAQ works without
export ADMIN_API_TOKEN=dev-admin-token

alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Web

```bash
cd apps/web
npm ci
export NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api
npm run dev
```

Open:

- Self-serve: http://localhost:3000/cliente-final
- Sales: http://localhost:3000/vendedor-alarmas
- Admin: http://localhost:3000/admin

### Run tests

```bash
# API
python -m pytest apps/api/tests -q

# Web unit
cd apps/web && npm test && npm run typecheck

# E2E (needs API running or mocked)
cd apps/web && npm run test:smoke:room-naming

# Everything
./scripts/run_all_tests.sh
```

---

## Mental model for new developers

### Where does wizard state live?

| Concern | Source of truth |
|---------|-----------------|
| Step position | `projects.status` + `projects.current_step` |
| Review edits | `reviews` table (JSON columns) + review bundle artifacts |
| Processing | `planner_runs` + workspace artifacts |
| Pricing | `kit_price_snapshots` |
| Checkout | `orders` |

Frontend derives visible step via `stepForProject(project)` — **always sync from API after mutations**, don't infer step locally.

### Dual-mode rule of thumb

If you touch a wizard API call from the web:

1. Pass `{ entryContext }` in `api.*()` calls for self-serve
2. Pass `{ actor, entryContext: "assisted_sales" }` for sales
3. Never hardcode `/plan/` — use `canonicalPlanPath(project)` pattern from `PlanJourney`

### Assistant rule of thumb

- Only mount `AssistantWidget` when `entry_context === "self_serve"`
- Context is rebuilt server-side per message — no client-side RAG
- FAQ exact match runs before LLM — changing FAQ in admin may take up to `ASSISTANT_CONFIG_CACHE_SECONDS` to propagate per worker

---

## Related documentation (read next)

| Doc | Topic |
|-----|-------|
| `docs/PROJECT_STRUCTURE.md` | Full repo map (updated in this commit) |
| `docs/WIZARD_DUAL_MODE_FUNCTIONAL_SPEC.md` | Product requirements |
| `docs/WIZARD_DUAL_MODE_ARCHITECTURE_PROPOSAL.md` | ADR-level design |
| `docs/WIZARD_CHAT_FAQ.md` | FAQ content reference |
| `docs/WIZARD_CHAT_TECHNICAL_PLAN.md` | Assistant implementation plan |
| `docs/VISUAL_GUIDANCE_DUAL_MODE_WIZARD_UX_PLAN.md` | Motion/guidance UX |

---

## Code review — findings

Review of commit `7909e575`. Ordered by severity. No blocking defects found for demo/staging; several production-hardening gaps.

### Medium — Sales authentication is header-spoofable

- **File:** `apps/api/app/deps.py` (~269–316), `apps/web/src/lib/salesAuth.ts`
- **Problem:** Any client sending `X-Actor-Role: sales` + `X-Actor-Email` gets full sales API access. Email is not verified.
- **Why it matters:** In production, a malicious user could list/create assisted projects and generate checkout links.
- **Suggested fix:** Replace with real IdP (OAuth/JWT), server-issued session tokens, or at minimum shared secret per seller tenant until proper auth ships.

### Medium — Assistant rate limit is in-process only

- **File:** `apps/api/app/services/assistant_rate_limit.py`, `assistant_service.py` (~408–413)
- **Problem:** `InMemoryRateLimiter` is a class-level singleton; limits don't aggregate across uvicorn workers or replicas.
- **Why it matters:** Effective rate limit = `limit_per_hour × worker_count`; abuse possible under load.
- **Suggested fix:** Redis/DB-backed limiter keyed by `project_id` + IP.

### Medium — Assistant config cache is per-worker

- **File:** `apps/api/app/services/assistant_service.py` (~45–47, 136–171)
- **Problem:** `_config_cache` is class-level. `invalidate_config_cache()` only clears the worker that handled the admin write.
- **Why it matters:** FAQ/prompt admin edits can be stale up to TTL on other workers.
- **Suggested fix:** Redis pub/sub invalidation or drop cache in favor of short DB reads.

### Medium — 403 redirect heuristic may send users to wrong wizard

- **Files:** `LegacyPlanRedirect.tsx` (~29–31), `PlanJourney.tsx` (~263–265)
- **Problem:** On HTTP 403, both components `router.replace` to `/vendedor-alarmas/plan/:id` assuming the project is assisted.
- **Why it matters:** A self-serve user missing `X-Entry-Context` gets pushed into the sales flow and hits another 403.
- **Suggested fix:** Redirect to `/cliente-final/plan/:id` when no sales actor, or show an explicit "open the correct link" error page.

### Low — FAQ fuzzy match can false-positive

- **File:** `apps/api/app/services/assistant_service.py` (~201–207)
- **Problem:** `_questions_match` returns true when `len(user_tokens) >= 3` and user tokens ⊆ FAQ tokens.
- **Why it matters:** Short paraphrases may match unrelated FAQ entries; user gets wrong canned answer without LLM verification.
- **Suggested fix:** Require higher overlap ratio or exact match only for short questions.

### Low — `current_step="review"` vs granular steps

- **Files:** `drawn_floorplan_service.py` (~70), `review_service.py` (~85)
- **Problem:** Several services still set `current_step="review"` while autosave uses `room-naming`, `main-entry`, etc.
- **Why it matters:** Works today because `stepForProject()` treats unknown step + `status=review` as `plan-validation`, but inconsistent for analytics and deep links.
- **Suggested fix:** Standardize on granular step IDs everywhere.

### Low — OpenAI adapter has no retry / timeout surfacing

- **File:** `apps/api/app/adapters/llm/openai.py`
- **Problem:** Single `httpx.post`; failures become generic 502 in router.
- **Suggested fix:** Retry on 429/5xx with backoff; map timeout to 504 with distinct client message.

### Low — Rate limit key uses raw client IP

- **File:** `apps/api/app/routers/assistant.py` (~31)
- **Problem:** `request.client.host` behind reverse proxy without trusted `X-Forwarded-For` collapses all users into one bucket.
- **Suggested fix:** Use `ProxyHeadersMiddleware` + trusted proxy config, or rate limit by `project_id` only.

### Residual test gaps

- E2E CI runs `room-naming` smoke only — no automated coverage for assistant chat, sales project creation, or dual-mode 403 paths.
- No integration test for multi-worker cache invalidation (expected — needs infra).
- `test_assistant_api.py` covers FAQ, price fallback, rate limit, and self-serve gate well.

### No blocking issues found for

- Dual-mode API isolation (`test_role_access.py` is thorough)
- Review autosave / room-naming persistence
- Migration ordering and FK constraints on order price revision
- Assistant gated to `self_serve` at both router and service layer

---

## Checklist for your first PR touching this area

- [ ] Run `alembic upgrade head` locally
- [ ] Pass correct `entryContext` / sales `actor` in all new `api.*` calls
- [ ] Add API test if you change `ensure_project_context_access` behavior
- [ ] If adding a wizard step: update `flow.ts`, `wizard-meta.ts`, `manifest.ts`, assistant FAQ seed
- [ ] Assistant changes: verify both FAQ path and LLM path; check `used_fallback` UX
- [ ] Run `npm test` + targeted pytest before push

---

## Changelog summary (by subsystem)

| Subsystem | Change |
|-----------|--------|
| **Routing** | Split B2C/B2B URLs; legacy redirect |
| **Auth** | Role + entry-context headers |
| **Wizard UI** | Room naming step, visual guidance, assistant widget |
| **Review** | Persisted room names + alarm panel; per-step validation |
| **Drawn plans** | API + `src/drawn_floorplan.py` |
| **Sales** | Seller hub + assisted project API |
| **Admin** | Matrix correction, assistant config, price revision |
| **CI** | GitHub Actions: API, web unit, Playwright |
| **Docs** | 10+ spec/plan docs + `PROJECT_STRUCTURE.md` |

---

*Generated from code review of commit `7909e575fb74746022bc58a25debb25ae72e46a7`.*
