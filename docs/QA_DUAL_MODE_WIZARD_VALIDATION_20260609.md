# QA Dual-Mode Wizard Validation - 2026-06-09

## Scope

Validated the local dual-mode wizard after the latest fixes, using the agreed bounds:

- Environment: local repo.
- Checkout: validate only up to the pre-submit/pre-redirect point.
- Sales credentials: no real credentials yet; seller access is simulated with the local sales actor header/localStorage contract.

Covered routes:

- `/cliente-final`
- `/cliente-final/plan/:projectId`
- `/vendedor-alarmas`
- `/vendedor-alarmas/plan/:projectId`

## Executive Result

Status: pass. The two previously tracked gaps have been resolved in the frontend and browser smoke coverage.

No blocking regression was found in the validated local contracts. The room naming fix is active in UI-level coverage: visible labels no longer expose "Detected room" or "Inferred room", placeholders are not saved as values, duplicates block progression, and final room names are saved before advancing to main-entry.

Planner-run polling now uses `GET /api/planner-runs/{planner_run_id}` while async analysis is active, showing a progress state before loading review. Browser smoke now also verifies `Magnetic Outdoor` in the recommended kit UI.

## Automated Evidence

Commands executed:

- `cd apps/web && npm test -- src/lib/api.test.ts src/components/journey/PlanJourney.test.tsx src/components/journey/SalesEntryPage.test.tsx`
  - Result: 26 passed.
- `cd apps/api && .venv/bin/python -m pytest tests/test_review_risk_proposal_flow.py tests/test_pricing_flow.py tests/test_checkout_flow.py tests/test_admin_workflows.py tests/test_role_access.py tests/test_project_upload_flow.py tests/test_planner_runs_api.py`
  - Result: 45 passed.
- `cd apps/web && CI=1 PLAYWRIGHT_PORT=3107 npm run test:smoke:room-naming`
  - Initial result: failed because the smoke still expected legacy `Detected room ...` labels.
  - Updated smoke to the new contract and added dual-mode checkout coverage.
  - Follow-up update: added async planner-run polling and recommended-kit Outdoor label coverage.
  - Final result: 5 passed.
- `cd apps/web && npm run typecheck`
  - Result: passed.

Updated browser smoke coverage in `apps/web/e2e/room-naming.spec.ts`:

- Room naming validates no visible `Detected room` or `Inferred room` text, uses `Area 1/2 room name`, rejects duplicate names, highlights selected room in canvas, and saves `room_names_json` with `current_step: "main-entry"`.
- Customer flow validates upload, preview filename, `POST /planner-runs`, `GET /planner-runs/:id` polling, and transition into plan validation only after success.
- Recommended kit browser coverage validates `Magnetic Outdoor` is visible in the proposal device list.
- Customer checkout validates pricing and stops at the self-serve checkout form without creating `/api/checkout-sessions`.
- Seller flow validates pricing and creates a sales-only checkout link through `/api/sales/projects/:id/checkout-link`, with no `/api/checkout-sessions` call.

## Contract Coverage

Plan upload and planner-run:

- Frontend upload calls `uploadFloorplan`, then `startPlannerRun`, then refreshes into plan validation.
- Frontend plan validation now polls active planner-runs through `GET /api/planner-runs/:id`, displays analysis progress, refreshes on `succeeded`, and surfaces terminal planner errors.
- Backend `test_planner_run_create_and_poll` covers `POST /api/projects/:id/planner-runs` and `GET /api/planner-runs/:id`.
- Browser smoke covers an in-progress planner-run progressing to `succeeded`.

Review substeps:

- Existing Vitest covers plan validation -> room naming -> main-entry routing.
- Existing API tests cover review approval blockers, autosave persistence, marker aliases, and approval.
- Playwright now covers room naming UI behavior and handoff to main-entry.

Room naming:

- Pass. Visible UI avoids "Detected room" / "Inferred room".
- Pass. Required names stay empty until the user types; placeholders are never saved.
- Pass. Case/whitespace duplicates block continuation.
- Pass. API blocks legacy approved reviews missing required room names.

Recommended kit and Outdoor labels:

- Pass at API integration level. `test_proposal_devices_use_saved_room_names` asserts saved room names are used and `Magnetic Outdoor` appears in recommended devices.
- Pass at browser level. Playwright validates `Magnetic Outdoor` is visible in the recommended kit device list.

Pricing:

- Pass. API pricing creates a EUR snapshot from backend catalog data and blocks missing products, missing active prices, failed proposals, and foreign proposals.
- Pass. Web price step creates a snapshot and enables checkout only when `checkout_available` is true.

Checkout:

- Self-serve: pass up to pre-submit. Browser smoke reaches the demo checkout form and verifies no `/api/checkout-sessions` request is made.
- Sales-only: pass. Browser smoke creates a link through `/api/sales/projects/:id/checkout-link`; API integration confirms link-only delivery and role-gating.

## Functional Regression Findings

No P0/P1 functional regression found in the automated local validation.

Resolved - Frontend polling for planner-run status:

- Added `getPlannerRun` to the web API client.
- Plan validation waits on active planner-runs, polls until terminal state, refreshes on success, and blocks review loading while artifacts are not ready.
- Covered by Vitest and Playwright.

Resolved - Browser smoke for Outdoor labels:

- Playwright now opens the recommended kit step and asserts `Magnetic Outdoor` is visible in the device list.

## Critical Manual Cases

Run these before release against a real local API/database seed, because mocks cannot prove storage, image serving, and full planner artifact timing:

1. `/cliente-final`
   - Create a new self-serve project.
   - Upload a real PNG/JPEG/PDF plan.
   - Confirm upload preview renders and planner-run transitions from processing to succeeded.
   - Confirm plan validation loads the review bundle and no room-name blockers leak into the plan validation step.
   - Name all required rooms with unique names; verify no visible "room/inferred" wording in labels.
   - Continue through main door and alarm panel substeps.
   - Generate/inspect recommended kit, confirm Outdoor labels for exterior devices.
   - Confirm final price, enter checkout details, stop before pressing the submit/payment simulation button.

2. `/vendedor-alarmas`
   - Save a local seller actor email.
   - Create/open an assisted sales project.
   - Upload a real plan and complete the same review substeps.
   - Confirm pricing uses the selected recommended proposal.
   - Continue to checkout and create the sales-only checkout link.
   - Confirm the link is shown as link-only and no email is sent.

3. Negative checks
   - Try duplicate room names with different case/whitespace.
   - Try continuing without required room names.
   - Try opening an assisted project from `/cliente-final/plan/:id` and a self-serve project from `/vendedor-alarmas/plan/:id`; confirm route/context rejection or redirect.
   - Try creating a sales checkout link with no sales actor; confirm it is blocked locally.
