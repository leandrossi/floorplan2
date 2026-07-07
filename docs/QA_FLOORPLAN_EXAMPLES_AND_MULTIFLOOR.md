# QA Test Plan: Floorplan Examples And Multi-Floor Support

Date: 2026-06-29

Status: implementation handoff

Source requirements:

- `docs/BA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md`
- `docs/TA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md`
- `docs/UX_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md`

## Purpose

This document defines the test strategy, coverage matrix, and concrete test cases for curated floorplan examples and multi-floor support. Use it to implement missing automated tests and run manual validation before release.

## Behavior Contract

| Area | Contract |
|------|----------|
| Floor count | Valid values: 1, 2, 3. Reject `< 1` and `> 3` on frontend and backend. |
| Source | Each floor receives a plan via upload, draw, or template. **Current implementation uses one `global_source_type` per project** — all floors share the same source type in v1. |
| Templates | DB-seeded catalog, deterministic ranking, up to 10 candidates, `pipeline_version = "template"`, converges to `review_bundle.json`. |
| Review | Floor-scoped patches, room names, and markers. No cross-floor bleed. All configured floors must be approved before risk/proposal. |
| Global hubs | Max 1 each: `panel`, `keyboard`, `siren_indoor`, `siren_outdoor`. Placed on main floor. Synthesis/move recorded in `technical_metadata_json.hub_policy`. |
| Sensors | Aggregated across floors in `device_counts_json`. Placements include `floor_id`. |
| Risk | Per-floor artifacts. Project-level generation fails if any configured floor cannot produce required visualization. |
| Reprocessing | Changing a floor source after processed results invalidates stale review, risk, proposal, selection, and pricing state. |
| Regression | Legacy single-floor upload and draw journeys remain unchanged. |

## Shipped Implementation Notes

These differ from the BA/UX spec and must be tested as shipped behavior until changed:

- Source selection is **project-global** via `PATCH /projects/{id}/floors/source`, not independent per floor.
- Multi-floor upload/template/draw flows require `POST /projects/{id}/floors/process-batch` after every floor is configured.
- Single-floor template/draw may auto-advance to plan validation without batch processing.
- Default floor labels: `Planta baja`, `Planta 1`, `Planta 2`.
- Main floor defaults to index `0`.

## Test Levels

```mermaid
flowchart TD
  A[Unit: matcher, hub aggregation] --> B[API integration: floors, templates, review, risk, proposals]
  B --> C[Frontend unit: FloorSetupStep, api client, switcher]
  C --> D[E2E smoke: single-floor regression + 2-floor template batch]
  D --> E[Manual: a11y, modes, reprocessing UX]
```

Priority rule: prove backend invariants first (hub caps, stale invalidation, floor isolation), then frontend wiring, then one browser smoke.

## CI Commands

```bash
# Backend
python -m pytest apps/api/tests -q

# Focused multifloor slice
python -m pytest apps/api/tests/test_project_floors_api.py \
  apps/api/tests/test_template_floorplans.py \
  apps/api/tests/test_floor_reprocessing.py \
  apps/api/tests/test_multifloor_review_risk_proposals.py -q

# Frontend unit + typecheck + build
cd apps/web && npm test && npm run typecheck && npm run build

# Current E2E smoke
cd apps/web && npm run test:smoke:room-naming

# Proposed after multifloor E2E lands
cd apps/web && npx playwright test e2e/multifloor-template.spec.ts
```

## Current Coverage Matrix

### Backend

| File | Covered today | Gaps |
|------|---------------|------|
| `apps/api/tests/test_project_floors_api.py` | Reject 4 floors; create 2 floors; global source; batch blocked until all floors configured | `floor_count=0`, `floor_count=3`, main-floor swap, floor rename, lock after processing |
| `apps/api/tests/test_template_floorplans.py` | Deterministic import/match; search endpoint | Invalid template rejection; exact-before-closest ordering; select creates `pipeline_version=template`; returns 10 when catalog allows |
| `apps/api/tests/test_floor_reprocessing.py` | Downstream invalidation; floor-scoped draw per floor | Price snapshot cleared; upload reprocess path |
| `apps/api/tests/test_multifloor_review_risk_proposals.py` | Floor review load/approve; per-floor risk; hub cap + sensor aggregate + `floor_id` | Patch isolation; block proposal until all approved; hub on main floor only; `hub_policy` metadata; pricing with aggregated counts; 3-floor path |
| `apps/api/tests/test_drawn_floorplan_api.py` | Legacy single-floor draw | Floor-scoped upload creates per-floor run |
| `apps/api/tests/test_review_risk_proposal_flow.py` | Single-floor review → proposal → pricing | No multifloor extension yet |
| `apps/api/tests/test_alembic.py` | Migration chain | Assert new tables exist: `project_floors`, `floorplan_templates` |

### Frontend

| File | Covered today | Gaps |
|------|---------------|------|
| `apps/web/src/components/journey/PlanJourney.test.tsx` | Single-floor upload/draw/review | Floor setup, template selector, floor switcher, reprocessing UX, per-floor risk/proposal |
| `apps/web/src/lib/flow.test.ts` | Status → step mapping | Floor-aware gating if extracted from `PlanJourney` |
| `apps/web/src/lib/api.test.ts` | Legacy endpoints | Floor and template API methods |
| `apps/web/e2e/room-naming.spec.ts` | Single-floor room naming + upload polling | Multi-floor and template paths |

### Shared helpers

- `apps/api/tests/multifloor_helpers.py` — use for new backend multifloor tests.
- `apps/api/tests/conftest.py` — client/db fixtures.

## Test Cases

Priority legend:

- **P0** — release blocker
- **P1** — important UX / contract coverage
- **P2** — follow-up / product drift tracking

### P0 — Floor setup API

| ID | Case | Steps | Expected | Automate in |
|----|------|-------|----------|-------------|
| F-01 | Valid floor counts | `PUT /api/projects/{id}/floors` with `floor_count` 1, 2, 3 | 200; correct number of floors; labels and indices match defaults | `test_project_floors_api.py` |
| F-02 | Reject zero floors | `floor_count: 0` | 422 | `test_project_floors_api.py` |
| F-03 | Reject four floors | `floor_count: 4` | 422 | `test_project_floors_api.py` (exists) |
| F-04 | One main floor | `main_floor_index: 1` on setup or patch | Exactly one `is_main_floor=true` | `test_project_floors_api.py` |
| F-05 | Batch gate | 2 floors, only one upload configured | `POST /floors/process-batch` → 409 | `test_project_floors_api.py` (exists) |
| F-06 | Global source lock | Project source `upload`; attempt draw upload for floor | 409 conflict | `test_project_floors_api.py` |
| F-07 | Project response shape | After setup, `GET /projects/{id}` | Includes `floor_count`, `floors`, `global_source_type`, `main_floor_index` | `test_project_floors_api.py` |

### P0 — Template catalog

| ID | Case | Steps | Expected | Automate in |
|----|------|-------|----------|-------------|
| T-01 | Seed + search | `POST .../template-floorplans/seed`, then `GET .../template-floorplans?...` | 200; candidates returned | `test_template_floorplans.py` (partial) |
| T-02 | Deterministic rank | Same counts searched twice | Same `template_id` order | `test_template_floorplans.py` (exists) |
| T-03 | Exact beats close | Counts matching one template exactly | First result has `match_quality=exact` | `test_template_floorplans.py` |
| T-04 | Fill to 10 | Catalog has ≥ 10 active templates | Search returns 10 candidates | `test_template_floorplans.py` |
| T-05 | Select materializes | `POST .../floors/{floor_id}/template-floorplan` | Floor `ready_for_review`; run `pipeline_version=template`; review bundle artifact exists | `test_template_floorplans.py` |
| T-06 | Invalid template rejected | Import template with invalid struct | Import fails; template not searchable | `test_template_floorplans.py` |
| T-07 | No runtime external fetch | Search/select endpoints | No outbound HTTP to external catalogs | manual or network stub |

Matcher unit cases (pure logic, no HTTP):

| ID | Case | Expected | Automate in |
|----|------|----------|-------------|
| T-U1 | Weighted distance | Bedroom/bath mismatch weighs more than lavadero mismatch | new `test_floorplan_template_matcher.py` or extend `test_template_floorplans.py` |
| T-U2 | Tie-breaker | Equal distance → more exact key matches wins → `template_id` ascending | same |
| T-U3 | Match quality labels | Distance 0 → `exact`; high exact count → `very_close`; else `close` | same |

### P0 — Multi-floor review, risk, proposal

| ID | Case | Steps | Expected | Automate in |
|----|------|-------|----------|-------------|
| R-01 | Floor-scoped review load | `GET .../floors/{floor_id}/review` | Response includes correct `floor_id` | `test_multifloor_review_risk_proposals.py` (exists) |
| R-02 | Patch isolation | Patch struct on floor 2; reload floor 1 review | Floor 1 patch unchanged | `test_multifloor_review_risk_proposals.py` |
| R-03 | Room name isolation | Duplicate name on same floor blocked; same name on different floors allowed | Server validation matches rule | `test_multifloor_review_risk_proposals.py` |
| R-04 | Approval gate | Approve only one of two floors; call `POST /proposals` | Blocked until all floors approved | `test_multifloor_review_risk_proposals.py` |
| R-05 | Per-floor risk | Approve all floors; `POST /risk` | One entry per floor; each `GET .../floors/{id}/risk` has overlay URL | `test_multifloor_review_risk_proposals.py` (exists) |
| R-06 | Risk fail-fast | One floor missing approved bundle/artifact | Project risk fails; no partial proposal from incomplete risk | `test_multifloor_review_risk_proposals.py` |
| P-01 | Hub caps | 2-floor approved project → proposals | `panel`, `keyboard`, `siren_indoor`, `siren_outdoor` each ≤ 1 | `test_multifloor_review_risk_proposals.py` (exists) |
| P-02 | Hub on main floor | Inspect proposal devices | All hub rows have `floor_id == main_floor_id` | `test_multifloor_review_risk_proposals.py` |
| P-03 | Hub policy metadata | Inspect `technical_metadata_json` | Contains `hub_policy.main_floor_id`, dropped/synthesized decisions | `test_multifloor_review_risk_proposals.py` |
| P-04 | Sensor aggregate | 2-floor project vs 1-floor baseline | Sensor counts sum across floors | `test_multifloor_review_risk_proposals.py` (partial) |
| P-05 | Pricing uses aggregate | Generate multifloor proposal → `POST /kit-price-snapshots` | Snapshot total matches aggregated device counts | new case in `test_multifloor_review_risk_proposals.py` or `test_pricing_flow.py` |
| P-06 | Device floor identity | Proposal devices | Every placement includes `floor_id` and valid `floor_index` | `test_multifloor_review_risk_proposals.py` |

Suggested backend helper flow for new cases:

```python
from multifloor_helpers import approve_floor, processed_multifloor_templates, setup_multifloor_project

project_id, floors = processed_multifloor_templates(client, 2)
# mutate one floor review, assert the other is unchanged
```

### P0 — Reprocessing

| ID | Case | Steps | Expected | Automate in |
|----|------|-------|----------|-------------|
| X-01 | Template swap invalidates downstream | Complete risk + proposal + selection; replace floor 0 template | `selected_proposal_id=null`; proposals list empty; affected review draft | `test_floor_reprocessing.py` (partial) |
| X-02 | Other floor must re-approve | After floor 0 reprocess | Floor 1 prior approval cannot be used for proposal until re-approved | `test_floor_reprocessing.py` |
| X-03 | New planner run created | Replace floor source | PlannerRun count increases for that floor | `test_floor_reprocessing.py` (exists) |
| X-04 | Price snapshot stale | Create price snapshot; reprocess a floor | Old snapshot cannot be used for checkout | `test_floor_reprocessing.py` |
| X-05 | Risk artifacts stale | Generate risk; reprocess one floor | Old risk must not satisfy proposal prerequisites | `test_floor_reprocessing.py` |

### P0 — Single-floor regression

| ID | Case | Expected | Automate in |
|----|------|----------|-------------|
| L-01 | Upload journey | Upload → planner run → review still works | `test_project_upload_flow.py`, `test_uploads_api.py` |
| L-02 | Draw journey | Draw → grid save → review still works | `test_drawn_floorplan_api.py` |
| L-03 | Review to checkout | Existing review/risk/proposal/pricing/checkout flow green | `test_review_risk_proposal_flow.py`, `test_pricing_flow.py`, `test_checkout_flow.py` |
| L-04 | Legacy project fields | Project without explicit floor rows | `active_upload`, `latest_planner_run` still populated for compatibility | `test_project_floors_api.py` or `test_projects_api.py` |
| L-05 | Single-floor template | 1 floor, template source | Can reach plan validation without batch when floor is `ready_for_review` | `test_template_floorplans.py` |

### P1 — Frontend unit

Target files:

- `apps/web/src/components/journey/FloorSetupStep.tsx`
- `apps/web/src/components/journey/FloorSetupComponents.tsx`
- `apps/web/src/lib/api.ts`
- `apps/web/src/components/journey/PlanJourney.tsx`

| ID | Case | Expected | Automate in |
|----|------|----------|-------------|
| UI-01 | Floor count selector | Buttons 1/2/3; clicking Continue calls `setupFloors` | new `FloorSetupStep.test.tsx` |
| UI-02 | Global source selector | Upload / Dibujar / Elegir ejemplo calls `setGlobalFloorSource` | `FloorSetupStep.test.tsx` |
| UI-03 | Per-floor upload | Active floor tab determines upload target floor id | `FloorSetupStep.test.tsx` |
| UI-04 | Template search | Submit counts calls `searchTemplateFloorplans`; renders candidates | `FloorSetupStep.test.tsx` |
| UI-05 | Batch CTA | Multi-floor all `source_configured` shows batch button; click calls `processFloorsBatch` | `FloorSetupStep.test.tsx` |
| UI-06 | Single-floor shortcut | 1 floor template ready auto-refreshes to plan validation | `FloorSetupStep.test.tsx` |
| UI-07 | Incomplete blocker | Missing file shows floor-specific error | `FloorSetupStep.test.tsx` |
| SW-01 | Switcher hidden for one floor | `FloorReviewSwitcher` returns null when `floors.length <= 1` | `FloorSetupComponents.test.tsx` |
| SW-02 | Tab semantics | `role=tablist`, active tab has `aria-selected=true` | `FloorSetupComponents.test.tsx` |
| API-01 | Floor endpoints | `setupFloors`, `setGlobalFloorSource`, `searchTemplateFloorplans`, `selectTemplateForFloor`, `processFloorsBatch`, `getFloorReview`, `getFloorRisk` hit correct URLs/methods | `apps/web/src/lib/api.test.ts` |
| PJ-01 | PlanJourney uses floor APIs | When `project.floors.length > 1`, review load/save uses floor-scoped client methods | extend `PlanJourney.test.tsx` |

Mock project fixture for frontend tests:

```typescript
const multifloorProject: Project = {
  ...baseProject,
  floor_count: 2,
  main_floor_index: 0,
  global_source_type: "template",
  floors: [
    {
      floor_id: "floor-0",
      floor_index: 0,
      label: "Planta baja",
      source_type: "template",
      status: "source_configured",
      is_main_floor: true,
      template_id: "res-2bed-1bath-001",
      active_upload: null,
      latest_planner_run: null,
      review_id: null,
    },
    {
      floor_id: "floor-1",
      floor_index: 1,
      label: "Planta 1",
      source_type: "template",
      status: "pending_source",
      is_main_floor: false,
      template_id: null,
      active_upload: null,
      latest_planner_run: null,
      review_id: null,
    },
  ],
  active_floor_id: "floor-0",
};
```

### P1 — E2E smoke

Add `apps/web/e2e/multifloor-template.spec.ts`.

| ID | Case | Flow | Expected |
|----|------|------|----------|
| E2E-01 | Single-floor upload regression | Keep in `room-naming.spec.ts` | Existing smoke stays green |
| E2E-02 | Single-floor draw regression | Extend smoke or separate spec | Draw path reaches validation |
| E2E-03 | 2-floor template batch | Qualify → 2 floors → global template → select both → batch → validation | Floor switcher visible; switching changes active matrix context |
| E2E-04 | Incomplete floor blocked | Configure only one of two floors | Continue blocked; incomplete floor identified |

Recommended Playwright approach:

- Mock API responses for deterministic floor/template payloads, same pattern as `room-naming.spec.ts`.
- Assert network calls for `PUT /floors`, `PATCH /floors/source`, `POST /floors/process-batch`.
- Assert visible floor labels `Planta baja` / `Planta 1`.

### P1 — Manual QA checklist

Run locally against real API when automated coverage is incomplete.

**Single-floor baseline (~15 min)**

- [ ] Upload PNG → validation → room names → main entry → panel → risk → proposal → price
- [ ] Draw canvas → same path
- [ ] 1 floor + template example → same path

**Multi-floor happy path (~20 min)**

- [ ] 2 floors, same global template source → batch → validate each floor → approve both
- [ ] Risk shows per-floor overlay via switcher
- [ ] Proposal cards show whole-home counts; floor filter shows only active-floor devices
- [ ] Price snapshot uses aggregated counts

**Edge cases (~15 min)**

- [ ] Replace template on one floor after proposal → stale proposal/price no longer current
- [ ] Continue with one floor incomplete → blocked with named floor
- [ ] Panel step on non-main floor → placement disabled with explanation
- [ ] Hub devices visible only on main floor in proposal preview

**Modes and accessibility (~10 min)**

- [ ] `self_serve`: guidance visible for floor count, template gallery, switcher
- [ ] `assisted_sales`: compact controls; guidance collapsed by default
- [ ] Keyboard navigation through floor switcher
- [ ] Screen reader announces active floor and status text, not color alone

### P2 — Contract drift / follow-up

| ID | Case | Notes |
|----|------|-------|
| D-01 | Mixed sources per floor | BA/UX require upload on floor 0 + template on floor 1. Current code uses global source only. Track as product gap unless scope changes. |
| D-02 | Per-floor source API | TA suggested independent source per floor; not shipped. |
| D-03 | Analytics events | Verify `web_floor_count_selected`, `web_template_floorplan_searched`, `web_floor_review_switched`, etc. |
| D-04 | 3-floor full journey | Repeat 2-floor happy path with three floors |
| D-05 | Migration compatibility | Old projects readable; no forced migration into multifloor setup |

## Implementation Backlog

Implement in this order.

### Step 1 — Close backend P0 gaps

Add to existing files:

**`apps/api/tests/test_project_floors_api.py`**

- `test_setup_floors_rejects_zero`
- `test_setup_floors_creates_three_floors`
- `test_main_floor_index_enforced`
- `test_upload_rejected_when_global_source_is_drawn`

**`apps/api/tests/test_template_floorplans.py`**

- `test_exact_match_ranks_first`
- `test_template_select_creates_template_pipeline_run`
- `test_search_returns_up_to_ten_candidates`
- `test_invalid_template_fails_import`

**`apps/api/tests/test_multifloor_review_risk_proposals.py`**

- `test_review_patch_on_floor_two_does_not_change_floor_one`
- `test_proposals_blocked_until_all_floors_approved`
- `test_hub_devices_placed_on_main_floor_only`
- `test_hub_policy_recorded_in_metadata`
- `test_multifloor_pricing_uses_aggregated_counts`
- `test_three_floor_template_flow_reaches_proposals`

**`apps/api/tests/test_floor_reprocessing.py`**

- `test_reprocessing_clears_price_snapshot`
- `test_reprocessing_requires_other_floor_reapproval`

**`apps/api/tests/test_alembic.py`**

- Assert metadata includes `project_floors` and `floorplan_templates`

### Step 2 — Frontend unit coverage

Create:

- `apps/web/src/components/journey/FloorSetupStep.test.tsx`
- `apps/web/src/components/journey/FloorSetupComponents.test.tsx`

Extend:

- `apps/web/src/lib/api.test.ts`
- `apps/web/src/components/journey/PlanJourney.test.tsx`

### Step 3 — Browser smoke

Create:

- `apps/web/e2e/multifloor-template.spec.ts`

Update CI in `.github/workflows/test.yml` only after the new spec is stable locally.

### Step 4 — Manual pass

Execute the manual checklist above and record results in a short validation note (same format as `docs/QA_DUAL_MODE_WIZARD_VALIDATION_20260609.md`).

## Exit Criteria

Release is test-ready when all are true:

- [ ] All P0 backend cases pass in CI
- [ ] Single-floor regression suite remains green
- [ ] At least one automated 2-floor path exists (API integration or E2E)
- [ ] No multifloor fixture produces `panel > 1` or duplicate hub devices
- [ ] Reprocessing clears `selected_proposal_id` and proposal list
- [ ] Per-floor risk artifacts exist for every configured floor before proposal generation succeeds
- [ ] Frontend tests cover `FloorSetupStep` and floor API client methods
- [ ] Manual a11y spot-check completed for floor switcher and template form

## Risks

| Risk | Why it matters | Mitigation |
|------|----------------|------------|
| Global source vs BA per-floor mixed sources | Wrong product expectation | Test D-01 explicitly; confirm release scope |
| Hub duplication | Broken business rule | P-01, P-02, P-03 against `multifloor_proposal_service.py` |
| Cross-floor coordinate bleed | Wrong devices on wrong matrix | R-02, SW-03, manual matrix inspection |
| Stale price/proposal after reprocess | Customer sees invalid offer | X-01, X-04, UI reprocessing states |
| Small template catalog | Search returns fewer than 10 | T-04 + UX non-blocking note |
| Large `PlanJourney.tsx` | Untested branches | Component-level tests instead of only shell tests |

## Key Code References

Backend:

- `apps/api/app/routers/floors.py`
- `apps/api/app/routers/template_floorplans.py`
- `apps/api/app/services/floor_service.py`
- `apps/api/app/services/floor_batch_service.py`
- `apps/api/app/services/template_floorplan_service.py`
- `apps/api/app/services/floorplan_template_matcher.py`
- `apps/api/app/services/multifloor_proposal_service.py`
- `apps/api/tests/multifloor_helpers.py`

Frontend:

- `apps/web/src/components/journey/FloorSetupStep.tsx`
- `apps/web/src/components/journey/FloorSetupComponents.tsx`
- `apps/web/src/components/journey/PlanJourney.tsx`
- `apps/web/src/lib/api.ts`
- `apps/web/src/lib/types.ts`
- `apps/web/src/lib/flow.ts`

## Handoff Notes

- Treat current single-floor upload/draw as the regression baseline for every change.
- Prefer backend tests for business invariants; use frontend tests for wiring and blocking UX.
- Do not rely on frontend-only validation for floor limits, hub caps, or stale-state rules.
- When implementing tests, reuse `multifloor_helpers.processed_multifloor_templates()` instead of duplicating setup boilerplate.
- If mixed per-floor sources become in scope, add a new section to this document rather than overloading the global-source cases.
