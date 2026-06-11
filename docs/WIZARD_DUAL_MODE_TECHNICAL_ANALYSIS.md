# Floorplan2 Dual-Mode Wizard Technical Analysis

Source spec: `docs/WIZARD_DUAL_MODE_FUNCTIONAL_SPEC.md`

## Current Behavior

The current product is already a multi-step Next.js wizard backed by a FastAPI API and a Python planner bridge.

Frontend facts:

- `apps/web/src/lib/flow.ts` defines `JourneyStep` as `qualification`, `upload`, `plan-validation`, `main-entry`, `electric-board`, `risk`, `proposals`, `price`, `checkout`, and `confirmation`.
- `stepForProject()` maps backend project status to one of those frontend steps. It does not know `room-naming` or `alarm-panel-location`.
- `apps/web/src/components/journey/PlanJourney.tsx` owns most wizard behavior in one component: qualification, upload, review, markers, risk, proposals, price, checkout.
- `ReviewStep` currently handles three stages through `ReviewStage = "plan-validation" | "main-entry" | "electric-board"`.
- `ReviewMode` currently supports `main_entry` and `electric_board`; markers are stored as `{ mainEntry, electricBoard }`.
- `MatrixViewport` already accepts `rooms` and `roomsInferred` matrices from the review bundle, so visual room highlighting has a useful base.
- `ProposalStep` displays each proposal device using the device's existing `label` field. It does not generate room-based labels.
- The wizard receives `project.entry_context`, but the UI does not significantly branch customer vs assisted-sales behavior.

Backend/API facts:

- `Project.entry_context` already exists in `apps/api/app/db/models/projects.py`.
- `POST /api/projects` accepts `entry_context` through `ProjectCreateRequest`.
- Public frontend project creation hardcodes `entry_context: "self_serve"` in `apps/web/src/lib/api.ts`.
- Admin/sales assisted project creation exists through `POST /api/admin/projects`; `AdminService.create_assisted_project()` creates `entry_context = "assisted_sales"` and starts at `current_step = "upload"`.
- Admin project listing already filters by `entry_context`.
- `reviews` table currently stores `main_entry_json`, `electric_board_json`, `struct_patch_json`, and `validation_json`.
- `ReviewUpdateRequest` and `ReviewResponse` expose `electric_board_json` directly.
- `ReviewService` passes `main_entry` and `electric_board` into `PlannerOrchestrator.validate_review()` and `approve_review()`.
- `ProposalService` stores planner devices into `Proposal.devices_json` without room-name enrichment.
- `PricingService` prices by aggregated `device_counts_json`, not by individual device label.
- `EventService` stores arbitrary event properties JSON, but event calls do not automatically include `entry_context`.

Planner/domain facts:

- `review_bundle.json` already contains `rooms` and `rooms_inferred` matrices, produced by `src/review_bundle_io.py`.
- `src/infrastructure/review_bundle_adapter.py` currently loads only `struct`, not room matrices.
- `packages/planner/planner/contracts.py` still names the second marker `electric_board`.
- `src/services/review_service.py`, `src/services/proposal_service.py`, `src/final_step05_plan_alarm.py`, and overlay contract docs still use `electric_board`.
- The deterministic planner uses room matrices to build engine rooms, but generated devices are not currently labelled from user-facing room names.

## Requirement Mapping

| Requirement area | Current support | Gap |
| --- | --- | --- |
| Dual mode `self_serve` / `assisted_sales` | Backend model, public create request, admin assisted creation, admin filter exist | Dedicated customer and sales routes are missing or not formalized; frontend copy/layout does not branch by `entry_context`; events lack automatic `entry_context` |
| Cliente-final detailed guidance | Upload guide exists; some step copy exists | No full mode-specific content model; no step-by-step visual guidance for all steps |
| Vendedor faster flow | Admin assisted project exists; admin list/detail exists | Wizard itself still customer-style and linear; no compact mode/help collapse; no seller shortcuts beyond admin pages |
| `room-naming` step | Review bundle includes room matrices; MatrixViewport can draw rooms | No frontend step, no room-name persistence, no API contract, no backend validation before proposals |
| Replace `electric-board` with alarm panel location | UI copy partly says "alarm panel" as fallback | DB/API/planner still named `electric_board`; router/electric access confirmation is not captured |
| Router/electric criteria | None | Need one persisted same-room router/electric access confirmation; meter distance and line-of-sight validation are out of scope for V1 |
| Device names from room names | Proposal devices have mutable `label`; devices usually have `cell` | No room-name map, no deterministic label generation, no fallback logic for openings/between-room devices |
| Assisted final proposal email | Admin checkout endpoint exists and uses same checkout model | Seller journey does not expose final proposal email action; email status UX is limited |

## Relevant Files And Flows

### Frontend Wizard

- `apps/web/src/lib/flow.ts`
  - Add `room-naming`.
  - Replace or alias `electric-board` with `alarm-panel-location`.
  - Update `journeySteps`, labels, `stepForProject()`, and tests.
- `apps/web/src/lib/types.ts`
  - Add `room_names_json` or structured room-name response.
  - Add `alarm_panel_location_json` and criteria fields.
  - Add proposal device `display_label` or update `label` contract.
- `apps/web/src/lib/api.ts`
  - Add optional `entry_context` to create project.
  - Add methods for room naming and alarm panel fields, or expand `saveReviewMarkers()`.
  - Add assisted checkout/proposal link client methods if exposed outside admin.
- `apps/web/src/components/journey/PlanJourney.tsx`
  - Split current `ReviewStep` responsibilities or add dedicated `RoomNamingStep`.
  - Replace `electricBoard` state with `alarmPanel` state at the UI level.
  - Add router/electric checkboxes or confirmations.
  - Add mode-specific copy/config based on `project.entry_context`.
  - Use room names when displaying proposal devices.
- `apps/web/src/components/journey/MatrixViewport.tsx`
  - Already supports room layers.
  - May need selected-room highlight, room click handling, and room label overlay.
- `apps/web/src/components/admin/AdminPages.tsx`
  - Assisted project creation/listing already exists.
  - Could add "Open assisted wizard" or "Send checkout link" state/action improvements.

### Backend API And Persistence

- `apps/api/app/db/models/review.py`
  - Add persisted room names and alarm panel fields.
  - Candidate fields:
    - `room_names_json`: list or dict keyed by stable room id.
    - `alarm_panel_json`: selected `[row, col]`.
    - `alarm_panel_criteria_json`: `{ "router_electric_access_confirmed": true, "same_room_as_router_electric_access": true, "electric_availability_confirmed": true, "confirmed_by": "customer|sales|unknown" }`.
  - Keep `electric_board_json` temporarily for planner compatibility or migrate it.
- New Alembic migration after `20260522_0005`.
- `apps/api/app/schemas/reviews.py`
  - Extend `ReviewUpdateRequest` and `ReviewResponse`.
  - Consider backward-compatible aliases during transition:
    - accept `alarm_panel_json`;
    - optionally return `electric_board_json` until frontend/tests migrate.
- `apps/api/app/services/review_service.py`
  - Load room matrices from bundle.
  - Initialize room-name defaults.
  - Validate required room names.
  - Validate alarm panel marker and router/electric criteria.
  - Map `alarm_panel_json` to planner `electric_board` only at planner boundary if using compatibility path.
- `apps/api/app/services/proposal_service.py`
  - Enrich `proposal.devices_json` after planner generation with room-based display names.
  - Store original planner label separately if needed.
  - Use deterministic sorting/numbering for duplicate devices in same room.
- `apps/api/app/schemas/proposals.py`
  - Optionally formalize device schema instead of `list[dict[str, object]]`.
- `apps/api/app/services/event_service.py` and callers
  - Add `entry_context` to event properties where a project is available.

### Planner / Legacy Engine Boundary

- `packages/planner/planner/contracts.py`
- `packages/planner/planner/review.py`
- `src/services/review_service.py`
- `src/final_step05_plan_alarm.py`
- `src/services/proposal_service.py`
- `src/review_bundle_io.py`
- `docs/OVERLAY_JSON_CONTRACT.md`

These still use `electric_board`. A full rename is higher risk because it touches review validation, approval artifacts, risk/proposal rendering, overlay markers, Streamlit-era screens, and tests.

## Recommended Technical Approach

Use a two-phase compatibility approach.

### Phase 1: Product Behavior With Compatibility Boundary

Implement the user-facing target behavior while keeping the planner contract stable.

- Frontend and API speak in terms of `alarm_panel_location`.
- Persist `alarm_panel_json` and criteria explicitly on `reviews`.
- At the planner boundary, pass `alarm_panel_json` as the legacy `electric_board` argument.
- Continue writing `electric_board` into `review_approved.json` for `final_step05_plan_alarm.py` compatibility, but also include `alarm_panel_location` and criteria in the approved payload.
- Enrich proposal devices with room-based labels after planner generation.

This keeps the hardest spatial planner path stable while delivering the new product behavior.

### Phase 2: Contract Cleanup

Once Phase 1 is verified:

- Rename planner contracts from `electric_board` to `alarm_panel_location`.
- Update `review_approved.json` contract and overlay docs.
- Remove compatibility aliases only after existing stored projects/artifacts are handled.

## Data Model Recommendation

Add fields to `reviews`:

```text
room_names_json: JSONB nullable
alarm_panel_json: JSONB nullable
alarm_panel_criteria_json: JSONB nullable
```

Suggested `room_names_json` shape:

```json
[
  { "room_key": "room_1", "source": "detected", "raw_id": 1, "name": "Dormitorio" },
  { "room_key": "room_2", "source": "detected", "raw_id": 2, "name": "Cocina" },
  { "room_key": "room_inferred_1", "source": "inferred", "raw_id": -1, "name": "Pasillo" }
]
```

Suggested `alarm_panel_criteria_json` shape:

```json
{
  "router_electric_access_confirmed": true,
  "same_room_as_router_electric_access": true,
  "electric_availability_confirmed": true,
  "confirmed_by": "customer",
  "notes": null
}
```

Why JSONB instead of new normalized tables for v1:

- Review state is already JSON-heavy and project-scoped.
- The room ids come from generated matrices, not a long-lived domain taxonomy.
- It is reversible and lower migration overhead.

When to normalize later:

- If room names need cross-project analytics.
- If sales/admin needs independent room-level audit history.
- If devices become install tasks assigned to rooms.

## Room Naming Technical Flow

1. Review bundle loads from artifact and includes `rooms` and `rooms_inferred`.
2. Backend derives stable room keys from unique matrix values:
   - `rooms > 0` becomes `room_<id>`.
   - `rooms_inferred < 0` becomes `room_inferred_<abs(id)>`.
3. Backend returns room candidates plus saved names in `ReviewResponse`.
4. Frontend renders a `RoomNamingStep` after plan validation.
5. User names/renames rooms; autosave updates `room_names_json`.
6. Backend blocks empty or duplicate required room names.
7. Proposal generation checks approved review has required room names.
8. Proposal device enrichment maps device cell to room:
   - Prefer explicit planner `room_id` if present and mapped.
   - Otherwise use device `cell` against `rooms`.
   - For devices on doors/windows between two rooms, choose the other room when one adjacent room already has a same-opening assignment; otherwise choose the first adjacent room by deterministic room id order.
   - If exact cell has no room, inspect neighboring interior cells deterministically.
   - If still unmapped, use fallback label `Other` or `Otro` and flag in `technical_metadata_json`.

## Device Label Algorithm

Input:

- Proposal devices with `device_type`, optional existing `label`, and `cell`.
- Saved room names.
- Review bundle room matrices.

Output:

- Each device gets a stable `display_label`.
- Existing planner `label` is preserved; UI and outward proposal surfaces prefer `display_label`.

Algorithm:

1. Resolve each device to a `room_key`.
2. Resolve device type display:
   - `pir` -> `PIR`
   - `magnetic` -> `Magnetico`
   - `pircam` -> `PIRCAM`
   - `panel` -> `Panel`
   - `keyboard` -> `Teclado`
   - unknown -> title-cased `device_type`.
   - unmapped room -> fallback room label `Other` or `Otro` based on active language.
3. Build base label: `<type display> <room name>`.
4. Group by `(device_type, room_key)`.
5. If group size is 1, use the base label.
6. If group size is greater than 1, sort by `(row, col, stable id)` and append `1..N`.

Examples:

- One PIR in Dormitorio: `PIR dormitorio`.
- Two magnetics in Cocina: `Magnetico cocina 1`, `Magnetico cocina 2`.

## Implementation Slices

### Slice 1: Step Contract And Mode Plumbing

Goal: make the wizard aware of target steps and mode without changing planner behavior.

Work:

- Add `room-naming` and `alarm-panel-location` to frontend `JourneyStep`.
- Keep a compatibility alias for backend `current_step = "review"` and any existing `electric-board`.
- Add dedicated customer and sales route entry points.
- Add mode-aware copy config keyed by `entry_context`.
- Add tests for `stepForProject()`.

Files:

- `apps/web/src/lib/flow.ts`
- `apps/web/src/lib/flow.test.ts`
- `apps/web/src/components/journey/wizard-meta.ts`
- `apps/web/src/components/journey/PlanJourney.tsx`
- `apps/web/src/components/journey/PlanJourney.test.tsx`

### Slice 2: Review Persistence Migration

Goal: store room names and alarm panel criteria.

Work:

- Add review JSON columns and Alembic migration.
- Extend schemas and responses.
- Update admin review response.
- Keep backward compatibility for `electric_board_json`.

Files:

- `apps/api/app/db/models/review.py`
- `apps/api/alembic/versions/<new>_dual_mode_review_fields.py`
- `apps/api/app/schemas/reviews.py`
- `apps/api/app/schemas/admin.py`
- `apps/api/app/services/admin_service.py`
- `apps/web/src/lib/types.ts`
- `apps/web/src/lib/api.ts`

Tests:

- `apps/api/tests/test_alembic.py`
- `apps/api/tests/test_review_risk_proposal_flow.py`
- `apps/api/tests/test_admin_workflows.py`
- `apps/web/src/lib/api.test.ts`

### Slice 3: Room Naming API And UI

Goal: user can name detected rooms and persist names.

Work:

- Extend `ReviewBundleAdapter` to expose room matrices and derived room candidates.
- Backend initializes default room names.
- Frontend renders `RoomNamingStep`.
- Matrix can highlight selected room.
- Autosave room names through review update.

Files:

- `src/infrastructure/review_bundle_adapter.py`
- `apps/api/app/services/review_service.py`
- `apps/api/app/schemas/reviews.py`
- `apps/web/src/components/journey/PlanJourney.tsx`
- `apps/web/src/components/journey/MatrixViewport.tsx`
- `apps/web/src/components/journey/Journey.module.css`

Tests:

- API test: review response includes room candidates and saves names.
- Web test: room naming blocks continue until required names exist.

### Slice 4: Alarm Panel Location Compatibility

Goal: replace board selection in the product while keeping planner stable.

Work:

- Rename UI state and copy from board to alarm panel.
- Add one router/electric access confirmation control.
- Save `alarm_panel_json` and criteria.
- In `ReviewService`, pass `alarm_panel_json` to legacy planner `electric_board`.
- Approved payload includes both legacy and new names.

Files:

- `apps/web/src/components/journey/PlanJourney.tsx`
- `apps/web/src/components/journey/MatrixViewport.tsx`
- `apps/api/app/services/review_service.py`
- `src/services/review_service.py`
- `packages/planner/planner/contracts.py` only if not using alias.
- `docs/OVERLAY_JSON_CONTRACT.md` when contract is formalized.

Tests:

- API test: approval blocked when panel marker or criteria missing.
- API test: approval writes legacy `electric_board` compatibility.
- Web test: CTA label is "Donde ponemos el panel de alarmas" and requires same-room router/electric access confirmation.

### Slice 5: Room-Based Device Labels

Goal: generated proposal devices show user-facing room names.

Work:

- Add room resolver helper.
- Enrich proposal devices before storing/returning them.
- Add `display_label` to device contract while preserving planner `label`.
- Add fallback/metadata for unmapped rooms.
- Update proposal UI to prefer `display_label`.

Files:

- `apps/api/app/services/proposal_service.py`
- `apps/api/app/schemas/proposals.py`
- `apps/web/src/lib/types.ts`
- `apps/web/src/components/journey/PlanJourney.tsx`
- Maybe `src/services/proposal_service.py` if labels should exist inside generated artifacts too.

Tests:

- API test: `PIR dormitorio` for a single device.
- API test: `Magnetico cocina 1`, `Magnetico cocina 2` for duplicates.
- API test: labels stable across repeated `GET /proposals`.
- Web test: proposal device list displays room labels.

### Slice 6: Assisted Sales Journey Actions

Goal: expose seller-optimized final proposal email in the wizard.

Work:

- If `project.entry_context === "assisted_sales"`, compact help and show sales actions.
- Add send final proposal email action on price/proposal surfaces.
- Reuse existing checkout-session creation model, but expose only email sending in V1.
- Block email send until selected proposal, valid price snapshot, customer email, and service address exist.

Files:

- `apps/web/src/components/journey/PlanJourney.tsx`
- `apps/web/src/lib/api.ts`
- `apps/web/src/components/admin/AdminPages.tsx`
- Potential new API route if seller wizard is not admin-authenticated.

Tests:

- Web test: assisted project shows compact content and final proposal email action.
- API/admin test: final proposal email blockers remain clear.

### Slice 7: Analytics

Goal: event data can distinguish mode and new steps.

Work:

- Add `entry_context` to frontend `api.trackEvent()` calls.
- Add backend helper to include `project.entry_context` in service-recorded events.
- Add new events from spec.

Files:

- `apps/web/src/components/journey/PlanJourney.tsx`
- `apps/api/app/services/event_service.py`
- Callers in `review_service.py`, `proposal_service.py`, `pricing_service.py`, `admin_service.py`.

Tests:

- `apps/api/tests/test_events_api.py`
- Service-level event assertions where existing tests already inspect events.

## Risks

- Renaming `electric_board` deeply can break planner review validation, approved artifacts, proposal rendering, and old tests. Use compatibility first.
- Room matrices can be large; returning candidates is cheap, returning full matrices already happens through artifact fetch. Avoid duplicating full matrices in API response.
- Device-to-room mapping for openings is ambiguous. Use the deterministic product rule for adjacent rooms and keep metadata for audit.
- Proposal labels may become stale if room names change after proposals are generated. Regenerate or invalidate proposals when room names change after approval.
- Assisted projects may now start without customer email/address, so backend must distinguish draft creation from final proposal email eligibility.
- Sales route must be gated to `sales` and `supervisor` roles; current admin token route/API gating may need a sales-specific path if roles are not currently granular enough.
- Pricing line items aggregate by device type. Per-room labels should not be forced into price line items unless business wants room-level itemization.
- Price snapshots and checkout sessions must include installation in totals and customer-facing line items.

## Validation Plan

Backend:

- Alembic migration applies and downgrades cleanly.
- Review load returns room candidates from a fixture review bundle.
- Room names autosave and persist.
- Approval blocks missing room names, missing alarm panel, or missing router/electric confirmations.
- Proposal generation enriches devices with deterministic room labels.
- Existing review/risk/proposal/pricing/checkout tests still pass through compatibility alias.
- Admin project detail exposes new review fields without breaking old consumers.

Frontend:

- `stepForProject()` maps review status to `room-naming` when room names are missing and to `main-entry`/`alarm-panel-location` as appropriate.
- Cliente-final mode renders detailed guidance.
- Assisted-sales mode renders compact guidance.
- Room naming highlights rooms and blocks continue when required names are empty.
- Alarm panel step blocks continue until marker and criteria are set.
- Proposal list displays room-based labels and duplicate numbering.

End-to-end:

- Self-serve happy path reaches checkout with room labels in proposals.
- Assisted-sales happy path creates project, uploads, names rooms, marks panel, selects proposal, and sends final proposal email.
- Existing paid-order flow remains unchanged.

## Final Implementation Decisions

1. `room-naming` is represented as a frontend journey step and derived from review state until the backend has a dedicated persisted `current_step` model for review substages.
2. Required room names must be saved before proposal generation. The UI shows room naming before main-entry/panel marking so the user finishes naming early, but backend enforcement belongs at proposal eligibility.
3. `electric_board_json` stays as a V1 compatibility alias. New UI/API fields use `alarm_panel_json`; the planner boundary maps `alarm_panel_json` to legacy `electric_board`.
4. `alarm_panel_criteria_json` uses a single router/electric access confirmation, plus same-room and electric-availability booleans. Separate router and electric markers are out of scope for V1.
5. Proposal devices return both the original planner `label` and a new `display_label`. Proposal UI, emails, order detail, and admin views prefer `display_label`.
6. Room-name changes after proposal generation invalidate generated proposals, price snapshots, and checkout sessions before payment. After payment, changes are handled only through an admin revision workflow.
7. The sales wizard uses a dedicated authenticated sales URL. The route can reuse current admin project APIs initially, but access must be limited to `sales` and `supervisor`.
8. Emails and order/admin detail should include room-based device labels so customer, sales, and installation handoff all refer to the same device names.
