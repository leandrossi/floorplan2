# Multi-floor Wizard Fix Implementation Handoff

> **Project:** `/home/leandrossi/dev/floorplan2`  
> **Audience:** implementation agent in a new chat  
> **Created:** 2026-07-01  
> **Source context:** code review of dual-mode wizard changes plus technical-analysis plan

---

## Goal

Fix the multi-floor wizard regressions end-to-end:

1. Plan check screen must show the original/reference plan again.
2. 2-floor and 3-floor workflows must be able to finish.
3. Users must not continue past room naming until every floor has required room names.
4. Active floor selection must not reset unexpectedly to the main floor.
5. Backend review state must preserve granular wizard progress instead of resetting to generic `review`.
6. Web typecheck/unit failures must be repaired.
7. Real Playwright coverage must verify the complete multi-floor workflow.

---

## Assumption / Product Rule

No blocking product question remains. Implement this behavior:

> Multi-floor review is **stage-gated**: every floor must complete the current stage before the wizard advances to the next stage.

Stage order for review:

```text
plan-validation -> room-naming -> main-entry -> alarm-panel-location/approval -> risk -> proposals
```

If one floor is incomplete, switch the UI to that floor and show a clear message explaining what remains.

---

## Current Evidence / Known Regressions

### 1. Active floor resets

File: `apps/api/app/api_responses.py`

- `build_project_response()` currently computes `active_floor_id` as the main floor:

```python
active_floor = next((f for f in floors if f.is_main_floor), floors[0] if floors else None)
```

Impact:

- `PlanJourney` initializes step-local `activeFloorId` from `project.active_floor_id`.
- Every refresh/step remount tends to reset the UI to the main floor.

### 2. Room naming checks only active floor

File: `apps/web/src/components/journey/PlanJourney.tsx`

Relevant symbols:

- `RoomNamingStep`
- `continueToMainEntry()`
- `saveRoomNamesNow()`

Current behavior:

- Saves and validates only `activeFloorId`.
- Calls `onContinue()` after the active floor passes.

Impact:

- Floor 2/3 can have empty required room names and the user can still advance.

### 3. Backend review step resets to generic `review`

File: `apps/api/app/services/review_service.py`

Relevant symbols:

- `load_for_floor()`
- `autosave_for_floor()`
- `approve_for_floor()`

Known issues:

- `load_for_floor()` sets `current_step="review"`.
- `approve_for_floor()` sets `current_step="review"` when not all floors are approved.
- `apps/web/src/lib/flow.ts` maps `status="review"` + unknown/generic step back to `plan-validation`.

Impact:

- Multi-floor completion can loop back to Plan check instead of continuing to the next incomplete floor/stage.

### 4. Plan check reference/original view is missing

File: `apps/web/src/components/journey/PlanJourney.tsx`

Relevant symbols:

- `sourcePlanForScope()`
- `ReviewStep`
- `FloorplanReference`

Current behavior:

- Reference panel uses floor/project upload previews.
- It does not prefer `review.artifacts.review_preview_url`.

Impact:

- Template/generated/floor-scoped flows can show “Upload preview unavailable” even when the review response contains a preview.

### 5. Typecheck failures

Observed failures:

- `apps/web/src/lib/types.ts`: `FloorplanSourceType` excludes backend-supported `"template"`.
- `apps/web/src/components/journey/FloorSetupComponents.tsx`: source labels do not handle `"template"`.
- `apps/web/src/components/journey/drawFloorplanUtils.ts`: `floorHasDrawnCanvas()` type rejects nullable `pipeline_version`.
- `apps/web/e2e/multifloor-template.spec.ts`: Playwright locator assertions use `toHaveTextContent()`, which TypeScript rejects.

---

## Implementation Plan

### Step 1 — Repair TypeScript/typecheck blockers first

Files:

- `apps/web/src/lib/types.ts`
- `apps/web/src/components/journey/FloorSetupComponents.tsx`
- `apps/web/src/components/journey/drawFloorplanUtils.ts`
- `apps/web/e2e/multifloor-template.spec.ts`

Tasks:

1. Update:

```ts
export type FloorplanSourceType = "upload" | "drawn" | "generated" | "template";
```

2. Add `"template"` handling in:
   - `methodPendingLabel()`
   - `methodConfiguredLabel()`
   - any exhaustive switches over `FloorplanSourceType`

3. Relax `floorHasDrawnCanvas()` type:

```ts
export function floorHasDrawnCanvas(
  floor: { latest_planner_run: { pipeline_version: string | null } | null },
): boolean {
  return floor.latest_planner_run?.pipeline_version === "drawn";
}
```

4. Replace invalid Playwright matcher:

```ts
await expect(locator).toContainText("...");
```

instead of:

```ts
await expect(locator).toHaveTextContent("...");
```

---

### Step 2 — Centralize active floor state in `PlanJourney`

File:

- `apps/web/src/components/journey/PlanJourney.tsx`

Modify:

- `PlanJourney`
- `RefreshOptions`
- `StepRouter`
- `ReviewStep`
- `RoomNamingStep`
- `RiskStep` / `ProposalStep` only if needed for consistent floor switcher behavior

Tasks:

1. Add top-level state:

```ts
const [activeFloorId, setActiveFloorId] = useState<string | null>(null);
```

2. When loading or refreshing a project:
   - preserve existing `activeFloorId` if it still exists in `nextProject.floors`,
   - otherwise use `options.activeFloorId`,
   - otherwise use `nextProject.active_floor_id`,
   - otherwise first floor.

3. Extend `RefreshOptions`:

```ts
type RefreshOptions = {
  step?: JourneyStep;
  activeFloorId?: string | null;
};
```

4. Pass `activeFloorId` and `setActiveFloorId` into `StepRouter`, then into `ReviewStep` and `RoomNamingStep`.

5. Remove step-local `useState(() => initialActiveFloorId(project))` from `ReviewStep` and `RoomNamingStep`.

Acceptance:

- Switching floors in Plan check, Room names, Main door, or Alarm panel does not reset when advancing/backing/refreshing.

---

### Step 3 — Compute backend `active_floor_id` as next incomplete review floor

File:

- `apps/api/app/api_responses.py`

Modify:

- `build_project_response()`

Recommended helper logic:

```python
def _active_floor_for_project(project: Project, floors: list[ProjectFloor]) -> ProjectFloor | None:
    if not floors:
        return None
    if project.status == "review":
        return next((floor for floor in floors if floor.status != "approved"), None) or next(
            (floor for floor in floors if floor.is_main_floor),
            floors[0],
        )
    return next((floor for floor in floors if floor.is_main_floor), floors[0])
```

Then use it for `active_floor_id`.

Acceptance:

- After approving floor 1 in a multi-floor project, the refreshed project points to the next unapproved floor.

---

### Step 4 — Preserve granular review `current_step`

File:

- `apps/api/app/services/review_service.py`

Modify:

- `load()`
- `load_for_floor()`
- `approve_for_floor()`

Tasks:

1. In `load_for_floor()`, do not reset to generic `review`.

Use:

```python
current_step = self._review_current_step(stage) if stage else (
    project.current_step if project.current_step in REVIEW_CURRENT_STEPS else "plan-validation"
)
self._projects.set_status(db, project, "review", current_step=current_step)
```

2. In non-floor `load()`, prefer `"plan-validation"` over `"review"` if no explicit stage exists.

3. In `approve_for_floor()`:
   - if all floors approved: `status="approved", current_step="risk"`
   - else: keep `status="review"` and `current_step="alarm-panel-location"` (or preserve current granular step if the frontend needs to remain in approval stage)

Acceptance:

- Review GETs do not bounce the frontend back to Plan check.
- Partial multi-floor approval keeps the user in the approval stage and advances to next floor.

---

### Step 5 — Restore original/reference plan in Plan check

File:

- `apps/web/src/components/journey/PlanJourney.tsx`

Modify:

- `ReviewStep`
- `sourcePlanForScope()` or local reference computation before rendering `FloorplanReference`

Tasks:

1. In Plan check, prefer review preview:

```ts
const referencePlanUrl = review?.artifacts.review_preview_url ?? sourcePlanUrl;
const referencePlanMime = review?.artifacts.review_preview_url ? "image/png" : sourcePlanMime;
```

2. Pass `referencePlanUrl` / `referencePlanMime` to `FloorplanReference`.

3. Keep existing fallback to upload preview/project artifacts.

Acceptance:

- Plan check shows the reference/original plan for upload, template, and generated floor flows.

---

### Step 6 — Add per-floor stage gates in the frontend

File:

- `apps/web/src/components/journey/PlanJourney.tsx`

Modify:

- `continueToRoomNaming()`
- `continueToMainEntry()`
- `continueToAlarmPanel()`
- `approve()`

Add helpers near `ReviewStep` / `RoomNamingStep`:

```ts
async function getReviewForFloorStage(floorId: string, stage: ReviewStage | "room-naming"): Promise<Review>
```

```ts
function floorHasRoomNameBlockers(review: Review): boolean
```

```ts
function reviewMissingMainEntry(review: Review): boolean
```

```ts
function reviewMissingAlarmPanel(review: Review): boolean
```

Recommended behavior:

#### Plan check -> Room names

- Save active floor.
- Verify each floor has no plan-validation blockers.
- If a floor has blockers, switch to it and show message.
- Only then `onStep("room-naming")`.

#### Room names -> Main door

- Save active floor room names.
- Fetch every floor review.
- If a floor has `roomNameBlockingErrors(review).length > 0`, switch to that floor and block.
- Only then `onStep("main-entry")`.

#### Main door -> Alarm panel

- Save active floor.
- Fetch every floor review.
- Require `main_entry_json` on every floor, unless product rules later say main door should only be on main floor.
- If missing, switch to that floor and block.
- Only then `onStep("alarm-panel-location")`.

#### Alarm panel / approve

- Save active floor.
- Approve current floor.
- If not all floors are approved, switch to next unapproved floor and stay in `alarm-panel-location`.
- If all floors approved, refresh into `risk`.

Important:

- Existing UI disables panel placement for non-main floors via `panelPlacementEnabled`. If backend requires alarm panel for every floor, this conflicts. Preferred narrow fix: for non-main floors, do not require panel marker and call `approveFloorReview()` only after backend validation allows it. If backend blocks non-main floors, adjust backend `approve_for_floor(require_markers=...)` policy to require panel only on main floor.

Acceptance:

- The user cannot continue past a stage until all relevant floors satisfy that stage.
- The UI takes the user to the exact floor that needs work.

---

### Step 7 — Add/expand Playwright coverage

File:

- `apps/web/e2e/multifloor-template.spec.ts`

Existing coverage:

- Stops after reaching Plan check.

Required new coverage:

1. **2-floor completion test**
   - configure 2 floors,
   - select catalog/generated plan,
   - reach Plan check,
   - confirm plan on both floors,
   - verify Room names blocks when second floor has missing names,
   - fill required names on floor 1 and floor 2,
   - mark main door/panel as required,
   - approve both floors,
   - reach diagnosis/proposals.

2. **3-floor completion test**
   - same path for 3 floors,
   - assert all three floors are required before diagnosis/proposals.

Mocking guidance:

- Extend `installMultifloorApi()` to persist per-floor review state:
  - `room_names_json`
  - `main_entry_json`
  - `alarm_panel_location_json`
  - `approved_at`
  - floor `status`
  - project `current_step`
- The mocked API should reject/block the same conditions the real app expects.
- This ensures the test fails on the current bug and passes only after the stage gates are implemented.

---

## Validation Commands

Run from WSL:

```bash
cd /home/leandrossi/dev/floorplan2/apps/web
PATH=/home/leandrossi/.nvm/versions/node/v22.22.3/bin:$PATH npm run typecheck
PATH=/home/leandrossi/.nvm/versions/node/v22.22.3/bin:$PATH npm test -- PlanJourney.test.tsx FloorSetupComponents.test.tsx drawFloorplanUtils.test.ts
PATH=/home/leandrossi/.nvm/versions/node/v22.22.3/bin:$PATH npx playwright test e2e/multifloor-template.spec.ts
```

Run API regression tests:

```bash
cd /home/leandrossi/dev/floorplan2
python -m pytest apps/api/tests/test_multifloor_review_risk_proposals.py apps/api/tests/test_project_floors_api.py -q
```

If local Python/Node environment differs, use the project’s existing test runner documented in:

- `docs/DEVELOPER_ONBOARDING_WIZARD_DUAL_MODE_UPDATE.md`
- `scripts/run_all_tests.sh`

---

## Acceptance Criteria

- [ ] Web typecheck passes.
- [ ] Existing targeted unit tests pass or are intentionally updated for the new multi-floor UX.
- [ ] Plan check shows original/reference plan for upload/template/generated flows.
- [ ] Active floor selection is preserved across review stages.
- [ ] User cannot continue from Room names until all required rooms on all floors are named.
- [ ] 2-floor workflow reaches diagnosis/proposals.
- [ ] 3-floor workflow reaches diagnosis/proposals.
- [ ] Playwright tests cover the above and fail against the old broken behavior.
- [ ] API tests confirm proposals/risk remain blocked until all floor reviews are approved.

---

## Suggested Prompt for Implementation Agent

```text
$implementation-engineer Read /home/leandrossi/dev/floorplan2/docs/MULTIFLOOR_WIZARD_FIX_IMPLEMENTATION_HANDOFF.md and implement the multi-floor wizard fixes exactly as scoped. Ask me any blocking questions first, wait for my answers, and only then produce the final implementation summary. Do not leave unresolved questions in the summary. Fix typecheck blockers, preserve active floor state, restore Plan check original/reference view, enforce per-floor stage gates, preserve granular backend review current_step, and add real Playwright coverage for 2-floor and 3-floor completion. Run the validation commands from the handoff and report any residual failures.
```

---

## Open Questions

None. The implementation can proceed with the stage-gated assumption above.
