# Technical Analyst Handoff: Floorplan Examples And Multi-Floor Support

## Purpose

This document translates `docs/BA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` into an implementation-ready technical handoff.

The recommended path is to keep the existing planner engine single-floor and add a multi-floor orchestration layer above it. Curated examples should become a third floor source backed by a database catalog and materialize the same `review_bundle.json` contract used by upload and draw.

## Current Behavior

The current product journey is single-floor:

1. Qualification
2. Upload file or draw manually
3. Plan validation
4. Room naming
5. Main entry selection
6. Alarm panel placement
7. Risk generation
8. Proposal generation
9. Price snapshot
10. Checkout

Confirmed repo evidence:

- Frontend journey state is flat in `apps/web/src/lib/types.ts`.
  - `Project` exposes `active_upload`, `latest_planner_run`, `selected_proposal_id`, and no `floor_count` or `floors`.
  - `Review` exposes one `planner_run_id`, one `struct_patch_json`, one marker set, and one room-name set.
  - `ProposalDevice` has `cell` and `room_id`, but no `floor_id`.
- Frontend entry selection lives in `apps/web/src/components/journey/PlanJourney.tsx`.
  - `UploadStep` currently supports only `file` and `draw`.
  - Review, room naming, main entry, and panel placement all assume one active matrix.
- Frontend routing lives in `apps/web/src/lib/flow.ts`.
  - `stepForProject()` maps one project status/current step to one global journey step.
- Frontend API calls live in `apps/web/src/lib/api.ts`.
  - Existing endpoints are project-scoped, not floor-scoped.
- Backend project response assembly lives in `apps/api/app/api_responses.py`.
  - `build_project_response()` returns one latest upload and one latest planner run.
- Backend persistence is single-floor:
  - `apps/api/app/db/models/projects.py`
  - `apps/api/app/db/models/floorplan_upload.py`
  - `apps/api/app/db/models/planner_run.py`
  - `apps/api/app/db/models/review.py`
  - `apps/api/app/db/models/proposal.py`
- Upload processing lives in `apps/api/app/services/planner_run_service.py`.
  - `create_and_execute()` creates one `PlannerRun` for one `FloorplanUpload`.
- Draw processing lives in `apps/api/app/services/drawn_floorplan_service.py`.
  - It creates a synthetic upload/run, writes step04 artifacts, and registers one `review_bundle`.
- Review logic lives in `apps/api/app/services/review_service.py`.
  - It resolves the latest processed run with a bundle and stores one draft/approved review.
- Proposal generation lives in `apps/api/app/services/proposal_service.py`.
  - It uses the latest approved review, runs step05 once per security level, and stores one set of devices/counts.
- Pricing lives in `apps/api/app/services/pricing_service.py`.
  - It prices `proposal.device_counts_json`, so it can work with multi-floor if proposal generation writes aggregated counts.
- Planner bundle I/O lives in `src/review_bundle_io.py`.
  - `review_bundle.json` is the key convergence contract: `struct`, `rooms`, `rooms_inferred`, `grid_shape`, `cell_size_m`, `struct_encoding`.
- Drawn floorplans already prove that non-upload sources can converge into the same review bundle contract through `src/drawn_floorplan.py`.

## Core Constraints

- Multi-floor homes are limited to 1, 2, or 3 floors.
- Backend must reject floor counts outside `1..3`.
- Every configured floor must have exactly one source type: upload, draw, or curated example.
- Every configured floor must be reviewed independently.
- Coordinates, room names, patches, markers, artifacts, and device placements must remain floor-scoped.
- The whole project must still produce one installation proposal.
- Sensor devices aggregate across floors.
- Hub devices are global and capped:
  - `panel`: max 1
  - `keyboard`: max 1
  - `siren_indoor`: max 1
  - `siren_outdoor`: max 1
- Global hub devices are placed on the main floor.
- Existing single-floor upload and draw behavior must keep working.
- Initial multi-floor behavior only needs to support new projects. Existing projects do not need to be migrated into the new multi-floor setup flow.
- Curated examples must be deterministic and versioned through repo-owned seed/import data, then persisted in the application database.
- External web floorplan catalogs may be used as research/seed input only. Runtime matching must not fetch from external catalogs.
- Once a floor has processed results, changing its source or floorplan starts a new processing run and invalidates stale downstream state for that project.
- Risk visualization is required per configured floor.
- No procedural generation or runtime external catalog import for this feature slice.

## Recommended Architecture

Add first-class project floors and keep existing planner runs single-floor.

Do not overload project-level `active_upload`, `latest_planner_run`, `review`, or `proposal` concepts to mean multiple floors. That will make "latest" queries unsafe and will leak coordinates across floors.

Recommended model:

- `Project` remains the aggregate installation.
- `ProjectFloor` becomes the per-floor setup/review unit.
- `FloorplanUpload`, `PlannerRun`, `Review`, and floor artifacts become floor-scoped.
- The existing planner still processes one matrix at a time.
- A new multi-floor proposal orchestrator runs/collects per-floor planner outputs and writes one aggregated project proposal.

## Data Model Changes

Add a new model/table:

`project_floors`

Suggested columns:

- `id`
- `project_id`
- `floor_index`
- `label`
- `source_type`
- `status`
- `is_main_floor`
- `template_id`
- `created_at`
- `updated_at`

Suggested values:

- `floor_index`: `0`, `1`, `2`
- default labels:
  - `0`: `Planta baja`
  - `1`: `Planta 1`
  - `2`: `Planta 2`
- `source_type`: `upload`, `drawn`, `template`
- `status`: `pending_source`, `processing`, `ready_for_review`, `review`, `approved`, `failed`

Add database-backed template catalog tables:

`floorplan_templates`

Suggested columns:

- `id`
- `template_id`
- `version`
- `label`
- `environment_counts_json`
- `cell_size_m`
- `grid_shape_json`
- `struct_json`
- `rooms_json`
- `rooms_inferred_json`
- `preview_asset_path`
- `source_name`
- `source_url`
- `license_notes`
- `is_active`
- `created_at`
- `updated_at`

Suggested constraints:

- Unique `(template_id, version)`.
- Only active, valid templates are eligible for user-facing matching.
- `environment_counts_json` must include the residential MVP keys.
- Matrix payload must validate against `review_bundle_io.STRUCT_ENCODING` before activation.

Optional supporting table:

`floorplan_template_imports`

- Stores import batch metadata, source references, validation result, and operator/admin notes.
- Use this for web-researched catalog ingestion so production matching remains deterministic and auditable.

Add `project_floor_id` to:

- `floorplan_uploads`
- `planner_runs`
- `reviews`
- `artifacts`

For risk artifacts, store floor identity on the artifact rows and/or in risk metadata so the frontend can load each floor's overlay independently.

For proposals, use one project-level proposal row per security level, but store floor-aware placement data:

- Keep `proposals.project_id`.
- Keep `proposals.device_counts_json` as aggregated whole-installation counts.
- Store `devices_json` with `floor_id`, `floor_index`, and `cell` for each placement.
- Add `technical_metadata_json.floor_outputs` with per-floor proposal artifact references and any aggregation decisions.

Do not create one selected proposal per floor. Selection remains project-level because pricing and checkout are for one installation.

Migration/compatibility:

- Product scope does not require migrating existing projects into multi-floor setup.
- Schema changes should not break existing single-floor projects or legacy routes.
- Legacy rows may keep `project_floor_id = null` if needed for compatibility.
- New multi-floor routes must require explicit `ProjectFloor` rows.
- Existing API response fields should remain available for compatibility:
  - `active_upload`
  - `latest_planner_run`
  - `available_artifacts`

## API Contract Changes

Extend `ProjectResponse` in `apps/api/app/schemas/projects.py` and `apps/web/src/lib/types.ts`:

```ts
export type Project = {
  project_id: UUID;
  status: string;
  current_step: string | null;
  entry_context: string;
  selected_proposal_id: UUID | null;
  selected_security_level: string | null;
  qualification: Qualification | null;
  floor_count: number;
  floors: ProjectFloor[];
  active_floor_id: UUID | null;
  active_upload: UploadSummary | null;
  latest_planner_run: PlannerRunSummary | null;
  available_artifacts: ArtifactSummary[];
};
```

Add:

```ts
export type FloorplanSourceType = "upload" | "drawn" | "template";

export type ProjectFloor = {
  floor_id: UUID;
  floor_index: number;
  label: string;
  source_type: FloorplanSourceType | null;
  status: string;
  is_main_floor: boolean;
  template_id: string | null;
  active_upload: UploadSummary | null;
  latest_planner_run: PlannerRunSummary | null;
  review_id: UUID | null;
};
```

Add floor setup endpoints:

- `PUT /projects/{project_id}/floors`
  - Body: `{ floor_count: 1 | 2 | 3, main_floor_index?: 0 | 1 | 2 }`
  - Creates/removes pending floors before processing begins.
  - Rejects `< 1` and `> 3`.
- `PATCH /projects/{project_id}/floors/{floor_id}`
  - Body: `{ label?: string, is_main_floor?: boolean }`
  - Ensures only one main floor.

Add floor-scoped source endpoints:

- `POST /projects/{project_id}/floors/{floor_id}/floorplan-uploads`
- `POST /projects/{project_id}/floors/{floor_id}/planner-runs`
- `POST /projects/{project_id}/floors/{floor_id}/drawn-floorplan`
- `PUT /projects/{project_id}/floors/{floor_id}/drawn-floorplan/grid`
- `GET /projects/{project_id}/template-floorplans?dormitorios=&banos=&cocina=&living_comedor=&lavadero=&cochera=&oficina_escritorio=`
- `POST /projects/{project_id}/floors/{floor_id}/template-floorplan`
  - Body: `{ template_id: string }`

Source replacement/reprocessing rule:

- Any floor-scoped source endpoint that changes a floor after processed results exist must create a new processing run.
- The backend must invalidate stale floor review state and project-level risk, proposals, selected proposal, price snapshots, and checkout eligibility.
- Do not let the frontend keep old downstream state current after a floor changes.

Add floor-scoped review endpoints:

- `GET /projects/{project_id}/floors/{floor_id}/review?stage=...`
- `PATCH /projects/{project_id}/floors/{floor_id}/review`
- `POST /projects/{project_id}/floors/{floor_id}/review/approve`

Keep project-level proposal/pricing endpoints:

- `POST /projects/{project_id}/proposals`
- `GET /projects/{project_id}/proposals`
- `POST /projects/{project_id}/proposal-selection`
- `POST /projects/{project_id}/kit-price-snapshots`

Risk endpoints can remain project-level for generation, but returned artifacts must be floor-aware:

- `POST /projects/{project_id}/risk`
  - Verifies all configured floors have approved reviews.
  - Generates risk output for each configured floor.
  - Fails the request if any configured floor cannot produce required risk visualization.
- `GET /projects/{project_id}/floors/{floor_id}/risk`
  - Returns the risk visualization payload/artifacts for one floor.

## Template Catalog

Add a database-backed, repo-seeded curated catalog.

Suggested seed/import locations:

- `apps/api/app/catalog/floorplan_templates/catalog.json`
- `apps/api/app/catalog/floorplan_templates/templates/*.json`
- `apps/api/app/catalog/floorplan_templates/previews/*.png`
- `apps/api/app/catalog/floorplan_templates/import_floorplan_templates.py`

Fixture contract:

```json
{
  "template_id": "res-2bed-1bath-001",
  "version": 1,
  "label": "2 dormitorios, 1 bano, living comedor",
  "environment_counts": {
    "dormitorios": 2,
    "banos": 1,
    "cocina": 1,
    "living_comedor": 1,
    "lavadero": 0,
    "cochera": 0,
    "oficina_escritorio": 0
  },
  "cell_size_m": 0.05,
  "grid_shape": [80, 80],
  "struct": [],
  "rooms": [],
  "rooms_inferred": [],
  "preview_image": "res-2bed-1bath-001.png"
}
```

Catalog ingestion:

- Web sources can be used to research or seed candidate templates.
- Only curated, normalized, license-reviewed templates should be imported.
- Import writes validated templates into `floorplan_templates`.
- Production search reads from the database, not from web sources.
- Seed data in the repository should be enough to recreate deterministic local/dev/test catalogs.

Template matching:

- Must be deterministic.
- Must return 10 candidates when the active database catalog has at least 10 usable templates.
- Exact matches rank first.
- Remaining slots are filled by nearest distance.
- Tie-breakers should be stable:
  1. lower weighted distance
  2. more exact environment count matches
  3. `template_id` ascending

Suggested weighted distance:

- `dormitorios`: weight 3
- `banos`: weight 3
- `cocina`: weight 2
- `living_comedor`: weight 2
- `lavadero`: weight 1
- `cochera`: weight 1
- `oficina_escritorio`: weight 1

Template materialization:

- Add `TemplateFloorplanService`.
- Load template payloads from active database rows.
- Validate matrix payloads against `review_bundle_io.STRUCT_ENCODING`.
- Write step04 artifacts and `review_bundle.json`.
- Register `review_bundle` and `review_preview` artifacts.
- Create a `PlannerRun` with `pipeline_version = "template"` and `status = "succeeded"`.
- Set the floor status to `review`.

Use the drawn path as the implementation pattern:

- `src/drawn_floorplan.py`
- `apps/api/app/services/drawn_floorplan_service.py`

## Backend Service Changes

Add:

- `apps/api/app/db/models/project_floor.py`
- `apps/api/app/services/floor_service.py`
- `apps/api/app/services/template_floorplan_service.py`
- `apps/api/app/services/multifloor_proposal_service.py`
- `apps/api/app/services/floorplan_template_import_service.py`
- `apps/api/app/routers/floors.py`
- `apps/api/app/routers/template_floorplans.py`

Modify:

- `apps/api/app/db/models/floorplan_upload.py`
- `apps/api/app/db/models/planner_run.py`
- `apps/api/app/db/models/review.py`
- `apps/api/app/db/models/artifact.py`
- `apps/api/app/db/models/proposal.py`
- `apps/api/app/routers/risk.py`
- `apps/api/app/schemas/projects.py`
- `apps/api/app/schemas/reviews.py`
- `apps/api/app/schemas/proposals.py`
- `apps/api/app/schemas/risk.py`
- `apps/api/app/api_responses.py`
- `apps/api/app/services/project_service.py`
- `apps/api/app/services/upload_service.py`
- `apps/api/app/services/planner_run_service.py`
- `apps/api/app/services/drawn_floorplan_service.py`
- `apps/api/app/services/review_service.py`
- `apps/api/app/services/risk_service.py`
- `apps/api/app/services/proposal_service.py`
- `apps/api/app/services/pricing_service.py`

Specific backend changes:

- Replace unsafe "latest by project" lookups in multi-floor paths:
  - `ProjectService.latest_upload()`
  - `ProjectService.latest_planner_run()`
  - `ReviewService._processed_run_with_bundle()`
  - `ReviewService.latest_approved()`
- Add floor-scoped variants:
  - `latest_upload_for_floor()`
  - `latest_planner_run_for_floor()`
  - `review_for_floor()`
  - `approved_reviews_for_project_floors()`
- Proposal generation should:
  - Verify all configured floors are approved.
  - Verify required floor-aware risk outputs exist if proposal generation depends on risk.
  - For each security level, run the existing single-floor proposal build for each floor.
  - Prefix every device with floor identity.
  - Merge sensor counts.
  - Cap hub devices globally.
  - Keep global hub devices on the main floor.
  - Store one ready proposal per security level.
- Pricing should not need major changes if `device_counts_json` is already aggregated.
- Risk generation should:
  - Run the existing risk logic against each approved floor bundle.
  - Store or expose a separate visualization payload per floor.
  - Include `floor_id` and `floor_index` in every risk artifact or metadata payload.
  - Fail the whole project-level risk generation if any configured floor cannot produce required visualization.
- Reprocessing should:
  - Mark old floor review state stale or superseded.
  - Invalidate project-level risk, proposal selection, proposals, price snapshots, and checkout readiness.
  - Preserve historical artifacts for debugging unless explicit cleanup is implemented.

## Hub Device Aggregation Policy

When aggregating per-floor planner outputs:

- Keep all sensor-like devices:
  - `pir`
  - `pircam`
  - `magnetic`
- Cap these at 1 each:
  - `panel`
  - `keyboard`
  - `siren_indoor`
  - `siren_outdoor`
- Prefer hub placements from the main floor.
- If the main-floor planner output lacks a hub placement but another floor has one, move or synthesize the hub placement onto a valid main-floor interior/door-adjacent cell depending on device type.
- Hub movement/synthesis must be deterministic and must never place a global hub on a non-main floor.
- Record aggregation decisions in `proposal.technical_metadata_json`, for example:

```json
{
  "hub_policy": {
    "main_floor_id": "...",
    "capped_device_types": ["panel", "keyboard", "siren_indoor", "siren_outdoor"],
    "dropped_duplicates": [
      { "device_type": "panel", "floor_id": "...", "reason": "global_cap" }
    ]
  }
}
```

## Frontend Changes

Modify:

- `apps/web/src/lib/types.ts`
- `apps/web/src/lib/api.ts`
- `apps/web/src/lib/flow.ts`
- `apps/web/src/components/journey/PlanJourney.tsx`
- `apps/web/src/components/journey/MatrixViewport.tsx`
- `apps/web/src/components/journey/Journey.module.css`

Recommended extraction from `PlanJourney.tsx`:

- `FloorSetupStep`
- `FloorSourceSelector`
- `TemplateFloorplanSelector`
- `FloorReviewSwitcher`
- `FloorProposalMatrix`

Frontend behavior:

- In the floorplan step, ask for floor count `1`, `2`, or `3`.
- Render one setup card per floor.
- Each floor chooses `upload`, `draw`, or `template`.
- Block continuation until every configured floor has a valid source and generated review bundle.
- Review steps show a floor switcher.
- Corrections, room names, main entry, and panel location are scoped to the active floor.
- Main entry is installation-level but selected on one floor.
- Alarm panel is selected only on the main floor.
- Risk step shows required per-floor visualizations through the same floor switcher pattern.
- Proposal step shows whole-installation counts and lets the user filter matrix/devices by floor.
- Price and checkout remain project-level.

## Suggested Implementation Sequence

1. Add DB/schema foundation.
   - Add `ProjectFloor`.
   - Add `project_floor_id` FKs.
   - Keep legacy single-floor rows compatible without requiring multi-floor migration.
   - Add `floorplan_templates` catalog tables and seed/import path.
   - Extend project response with `floor_count` and `floors`.

2. Floor setup API.
   - Add floor count creation/update.
   - Add one-main-floor enforcement.
   - Keep existing single-floor routes working.

3. Floor-scope existing upload and draw.
   - Add floor-scoped routes.
   - Update services to write `project_floor_id`.
   - Keep legacy project-scoped upload/draw as wrappers around the default floor.

4. Floor-scoped review.
   - Add floor-scoped review load/autosave/approve.
   - Replace latest-project review lookups in new paths.
   - Ensure patches and room names cannot cross floors.

5. Template catalog.
   - Add database table, seed/import workflow, fixture format, and validator.
   - Add deterministic matcher.
   - Add template materialization service.
   - Add template selection UI.

6. Per-floor risk visualization.
   - Floor-scope risk generation from approved reviews.
   - Store floor-aware risk visualization artifacts.
   - Add frontend risk floor switcher/overlay loading.

7. Multi-floor proposal aggregation.
   - Require all floors approved.
   - Require per-floor risk outputs where needed.
   - Run single-floor proposal generation per floor.
   - Aggregate counts and annotate placements.
   - Enforce hub caps.
   - Store one project-level proposal per security level.

8. Frontend multi-floor journey.
   - Add floor setup UI.
   - Add floor-scoped source calls.
   - Add review switcher.
   - Add per-floor risk views.
   - Add proposal floor filter.
   - Preserve current single-floor behavior.

9. Tests and regression.
   - Add backend tests first for constraints and aggregation.
   - Add frontend tests for source selection and floor isolation.
   - Add one e2e smoke for 2-floor mixed sources if practical.

## Test Plan

Backend tests:

- `apps/api/tests/test_project_floors_api.py`
  - Creates 1, 2, 3 floors.
  - Rejects 0 and 4 floors.
  - Enforces one main floor.
  - Blocks floor changes after processing begins unless explicitly supported.
- `apps/api/tests/test_floor_scoped_sources.py`
  - Upload source creates upload/run/artifacts for the selected floor.
  - Draw source creates run/artifacts for the selected floor.
  - Existing legacy single-floor upload/draw still works.
- `apps/api/tests/test_template_floorplans.py`
  - Database catalog seed/import loads.
  - Invalid templates fail validation.
  - Matching is deterministic.
  - Exact matches rank before closest matches.
  - Returns 10 candidates when catalog size allows.
  - Selecting template creates `pipeline_version = "template"` run and review bundle.
- `apps/api/tests/test_floor_reprocessing.py`
  - Changing a source after processed results creates a new run.
  - Reprocessing invalidates stale review, risk, proposal, selected proposal, and price state.
- `apps/api/tests/test_multifloor_review_flow.py`
  - Review patches on floor 2 do not affect floor 1.
  - Room names are floor-scoped.
  - Cannot approve project proposal until all floors are approved.
- `apps/api/tests/test_multifloor_risk.py`
  - Risk generation creates visualization artifacts for every configured floor.
  - Risk payloads include `floor_id` and `floor_index`.
  - Project-level risk generation fails if any configured floor cannot produce required visualization.
- `apps/api/tests/test_multifloor_proposals.py`
  - Devices include `floor_id`.
  - Sensor counts aggregate.
  - Hub devices cap at 1 each.
  - Hub devices are on the main floor.
  - Pricing uses aggregated counts.

Frontend tests:

- Update `apps/web/src/lib/api.test.ts`.
  - Floor endpoints.
  - Template candidate/select endpoints.
  - Floor-scoped review endpoints.
- Update `apps/web/src/lib/flow.test.ts`.
  - Multi-floor setup remains in floorplan step until all floors have valid sources.
  - Review remains blocked until all floor reviews are approved.
- Update `apps/web/src/components/journey/PlanJourney.test.tsx`.
  - Renders floor count selector.
  - Renders one setup section per floor.
  - Supports upload/draw/template per floor.
  - Keeps room names isolated by floor.
  - Shows per-floor risk overlays through the floor switcher.
  - Shows proposal devices by active floor.
- Update `apps/web/e2e/room-naming.spec.ts` or add a new e2e.
  - Single-floor upload regression.
  - Single-floor draw regression.
  - 2-floor smoke with at least one template floor.

Migration tests:

- Update `apps/api/tests/test_alembic.py`.
- Verify schema migration applies without requiring historical multi-floor migration.
- Verify old proposals remain readable.

## Risks

- The current code uses "latest by project" queries. Those are unsafe once multiple floor runs/reviews exist.
- Proposal generation can duplicate hub devices if each floor output is naively summed.
- Devices currently lack floor identity, so proposal rendering can mix coordinates unless `floor_id` is added everywhere.
- `PlanJourney.tsx` is already large. Multi-floor work should extract components during implementation.
- Template quality can pass code validation but still produce poor UX. Add fixture validation, previews, and enough catalog coverage.
- Partial failure should not create a whole-home proposal. Multi-floor proposal generation should fail unless every configured floor is complete.
- Web-researched catalog data can introduce licensing or normalization risk before import.
- Per-floor risk visualization makes risk artifacts part of the floor contract; a project-level-only fallback is not sufficient for v1.
- Floor reprocessing can leave stale downstream state unless invalidation is centralized in backend services.

## Implementation Assumptions

- Existing planner matrix encoding remains unchanged: `0 exterior`, `1 wall`, `2 window`, `3 door`, `4 interior`.
- Each floor is represented as an independent 2D matrix.
- No RF range, cabling, repeater, stairs, or vertical connectivity modeling is required.
- The main floor defaults to floor index `0`.
- Existing single-floor projects should continue to use the current UX unless the user chooses templates or more than one floor.
- Endpoint names above are recommended and can be adjusted, but floor identity must remain explicit in backend contracts.
- Initial multi-floor implementation applies to new projects. Historical project migration into multi-floor setup is not required.
- Production template matching reads from the application database.
- Floorplan modification after processed results means a new processing run, not in-place mutation of current results.
- Required risk visualization is per floor.

## Resolved Questions

No blocking technical questions remain.
