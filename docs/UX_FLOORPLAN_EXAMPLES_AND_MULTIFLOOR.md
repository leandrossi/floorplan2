# UX Implementation: Floorplan Examples And Multi-Floor Support

Date: 2026-06-29

Status: implementation handoff

Source requirements:

- `docs/BA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md`
- `docs/TA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md`
- `docs/WIZARD_DUAL_MODE_FUNCTIONAL_SPEC.md`
- `docs/VISUAL_GUIDANCE_DUAL_MODE_WIZARD_UX_PLAN.md`
- `cursor_floorplan_tasks/tasks/Wizar task/WIZARD_UI_SCREEN_BLUEPRINTS.md`

## Scope

This document defines the UX implementation for adding curated floorplan examples and multi-floor setup to the current Next.js wizard in `apps/web`.

It covers:

- Floor count selection for 1, 2, or 3 floors.
- Per-floor source setup using upload, manual drawing, or curated example.
- Curated template search, ranking display, preview, and selection.
- Per-floor validation, room naming, main entry, and alarm panel placement.
- Per-floor risk visualization.
- One project-level proposal, price, checkout, and confirmation path.
- Mode-specific behavior for `self_serve` and `assisted_sales`.
- Frontend component structure, states, accessibility, analytics, and acceptance criteria.

It does not cover:

- Legacy Streamlit UX.
- Procedural or AI-generated floorplans.
- More than 3 floors.
- Commercial room taxonomy beyond the residential MVP list.
- RF range, cable length, repeaters, stairs, or vertical connectivity modeling.
- Multiple panels, multiple keyboards, or multiple sirens by floor.
- Backend database migrations or service implementation details beyond frontend-facing contract expectations.

## Current UX Baseline

The current journey is a single-floor wizard:

1. `qualification`
2. `upload`
3. `plan-validation`
4. `room-naming`
5. `main-entry`
6. `alarm-panel-location`
7. `risk`
8. `proposals`
9. `price`
10. `checkout`
11. `confirmation`

Current frontend constraints:

- `apps/web/src/components/journey/PlanJourney.tsx` owns the wizard shell and step implementations.
- `UploadStep` only supports `file` and `draw`.
- `ReviewStep`, `RoomNamingStep`, and `ProposalStep` load project-level review/artifact state.
- `apps/web/src/lib/types.ts` models one `active_upload`, one `latest_planner_run`, one `Review`, and proposal devices without `floor_id`.
- `apps/web/src/lib/flow.ts` resolves one project status into one global step.
- The current `MatrixViewport` renders one matrix at a time, which is still the right primitive for multi-floor if the caller passes the active floor matrix.

UX implication: multi-floor should be an orchestration layer above the existing single-matrix workspaces. Do not turn the matrix into a 3D or stacked-floor editor.

Implementation scope decision: the first multi-floor release only needs to support new projects. Existing project migration into the new multi-floor setup flow is not required.

## UX Principles

- Keep the floorplan as the hero. Floor controls should frame the matrix, not compete with it.
- Keep one primary action per screen.
- Make floor identity visible whenever a user can edit coordinates, room names, markers, or device overlays.
- Treat single-floor upload and draw as the compatibility baseline.
- Treat changes after processed floor results as new processing, not in-place edits of the current result.
- Use progressive disclosure. Users should not see all future floors' validation details while configuring the first source.
- Use plain residential language in `self_serve`.
- Use compact, repeatable controls in `assisted_sales`.
- Red remains reserved for risk and blocking errors.

## Primary User Flow

### Single-Floor Existing Path

For a 1-floor project where the user chooses upload or draw:

1. User completes qualification.
2. User lands on the floorplan step.
3. User keeps `1 floor`.
4. User chooses upload or draw.
5. The wizard continues into the existing validation flow with minimal extra UI.

The user should not feel forced through a new multi-floor setup workflow if they are doing the old single-floor path.

### Single-Floor Example Path

1. User completes qualification.
2. User lands on the floorplan step.
3. User keeps `1 floor`.
4. User chooses `Choose example`.
5. User enters residential environment counts.
6. System shows 10 ranked examples.
7. User selects the closest example.
8. The selected template materializes a valid review bundle.
9. User validates the plan, names rooms, selects main entry, places panel, and continues as usual.

### Multi-Floor Path

1. User completes qualification.
2. User selects floor count: 1, 2, or 3.
3. User sees one setup card per floor.
4. Each floor independently chooses one source: upload, draw, or example.
5. The user completes source setup for every configured floor.
6. The wizard enters validation with a persistent floor switcher.
7. Each floor is validated separately.
8. Room names are completed per floor.
9. Main entry is selected once for the installation and includes floor identity.
10. Alarm panel location is selected on the main floor only.
11. Risk is generated for the whole installation and visualized separately per floor.
12. Proposals show aggregated device counts and floor-filtered device placement.
13. Price and checkout remain project-level.

## Floor Vocabulary

Use these default labels:

- Floor index `0`: `Planta baja`
- Floor index `1`: `Planta 1`
- Floor index `2`: `Planta 2`

Use these source labels:

- API source `upload`: UI label `Subir archivo`
- API source `drawn`: UI label `Dibujar`
- API source `template`: UI label `Elegir ejemplo`

Use this residential MVP taxonomy in the template search form:

- Dormitorios
- Banos
- Cocina
- Living/comedor
- Lavadero
- Cochera
- Oficina/escritorio

## Journey Model

The wizard should keep the current top-level step sequence. Multi-floor adds substructure inside the existing steps instead of adding many top-level stepper items.

Recommended top-level mapping:

- `upload`: rename visually to `Floorplan setup` where useful. This step owns floor count, source cards, upload/draw/template selection, and source processing.
- `plan-validation`: validate active floor matrix with floor switcher.
- `room-naming`: name rooms on active floor with floor switcher and completion status.
- `main-entry`: choose one main entry for the installation, with floor switcher.
- `alarm-panel-location`: place global panel on the main floor.
- `risk`: show whole-installation diagnosis with floor-filtered visuals if available.
- `proposals`: show whole-installation proposal with per-floor device views.
- `price`, `checkout`, `confirmation`: project-level screens, with a compact floor summary only when useful.

Do not add top-level steps like `floor-1-validation`, `floor-2-validation`, or `floor-3-validation`. That makes the stepper noisy and breaks the existing mental model.

## State Inventory

### Floor Setup State

The floorplan setup step must represent these states:

- No floor count saved yet.
- Floor count saved with pending floor cards.
- Source not selected for one or more floors.
- Upload source selected, file not chosen.
- Upload selected and processing.
- Upload failed with retry/replace action.
- Draw source selected, canvas preset not confirmed.
- Draw canvas created and ready for validation.
- Template source selected, counts not entered.
- Template search loading.
- Template candidates empty because catalog has fewer than expected entries.
- Template candidates loaded.
- Template selected and materializing review bundle.
- Template materialization failed.
- All floors ready for validation.
- Floor source changed after processed results, starting new processing.

Continuation is blocked until every configured floor has a selected source and a generated review bundle. Active processing is visible in the setup state, but it does not count as complete.

If a floor already has processed results and the user changes the source or selected floorplan, the UI must clearly communicate that a new processing run will start and downstream review/risk/proposal results will be replaced.

### Per-Floor Review State

For each floor:

- Not ready for review.
- Processing.
- Review ready.
- Review has blocking errors.
- Review corrections autosaving.
- Review corrections saved.
- Review save failed.
- Review approved.

The UI must not let a user leave the review block or generate a proposal while any configured floor remains incomplete.

### Room Naming State

For each floor:

- No rooms loaded.
- Rooms loaded, names missing.
- Duplicate names.
- Server-side validation error.
- Autosaving.
- Saved.
- Complete.

Room completion should be visible in the floor switcher so the user understands which floor is blocking progress.

### Marker State

Main entry:

- No main entry selected.
- Main entry selected on a specific floor.
- Saved.
- Save failed.

Alarm panel:

- Main floor not known.
- Main floor known.
- Panel not placed.
- Panel placed on main floor.
- User attempts to place panel on non-main floor.
- Criteria missing or unconfirmed.
- Saved.

Panel placement must not be available on non-main floors. Show the non-main floor matrix as view-only if the user switches floors during this step.

### Proposal State

The proposal step must represent:

- Waiting for all floors to be approved.
- Generating whole-installation proposals.
- Proposal generation failed because one floor failed.
- Proposal generation succeeded.
- Aggregated counts available.
- Floor-filtered matrix unavailable for one floor.
- Device selected in list and highlighted on active floor matrix.
- Selected package saved.

The primary proposal cards show the whole installation. Floor filters affect placement preview and device list only.

### Reprocessing State

When a user changes a floor after processed results exist:

- Show a confirmation explaining that the floor will be processed again.
- Identify downstream results that will be replaced: review approval, risk visualization, proposal, price, and checkout readiness.
- Keep the floor card in processing state until the new run produces a valid review bundle.
- Do not allow old risk/proposal/price state to appear current after reprocessing starts.

## Screen Specifications

### Floorplan Setup

Objective: choose the number of floors and complete a valid source for each floor.

Primary action:

- `Continue to plan check` when every floor is ready.

Secondary actions:

- Change floor count before source processing begins.
- Rename floor.
- Change main floor.
- Replace source for a floor before validation approval.

Desktop layout:

- Main workspace: stacked floor setup cards, one card per floor.
- Side panel: explanation, completion checklist, and visual guidance.
- For single-floor upload/draw, preserve the existing upload console feel and keep the current preview/guide panel.

Mobile layout:

- Floor count first.
- One floor card expanded at a time.
- Completion summary sticky near the bottom CTA.

Self-serve copy:

- Title: `Como queres agregar el plano de tu casa?`
- Subtitle: `Podemos trabajar con un archivo, un dibujo simple o un ejemplo parecido a tu vivienda.`
- Floor count label: `Cuantas plantas tiene la vivienda?`
- Helper: `La instalacion usa un solo panel de alarma para toda la casa.`
- CTA: `Continuar a revisar el plano`

Assisted-sales copy:

- Title: `Configuracion de planos`
- Subtitle: `Defini plantas y origen del plano para cada una.`
- CTA: `Validar plantas`

Blocking errors:

- `Elegi una opcion para {floor_label}.`
- `{floor_label} todavia esta procesando el plano.`
- `No pudimos preparar {floor_label}. Reintenta o cambia el origen.`

### Floor Source Card

Objective: make each floor's source explicit and independently recoverable.

Required content:

- Floor label.
- Source selector: upload, draw, example.
- Status chip.
- Main floor marker when applicable.
- Last successful source summary.
- Replace/reprocess action when allowed.

Source selection behavior:

- Selecting upload opens file picker area for that floor.
- Selecting draw opens canvas size selection for that floor.
- Selecting example opens environment count form and template results for that floor.
- Changing source after successful materialization requires explicit confirmation and starts a new processing run for that floor.
- After reprocessing starts, stale review, risk, proposal, price, and checkout state must not be presented as current.

Accessibility:

- Use a radio group or segmented control with `aria-label="{floor_label} source type"`.
- Status chips must expose text, not color only.
- The main floor control must be reachable by keyboard and announce when it changes.

### Template Floorplan Selector

Objective: let the user find a close existing floorplan without drawing from scratch.

Entry point:

- Source option `Elegir ejemplo` inside a floor card.

Input:

- Seven numeric count fields for the MVP room taxonomy.
- Minimum value `0`.
- Bedrooms and bathrooms should be visually first.
- Cocina and living/comedor should default to `1` only if product confirms defaults later. For this doc, do not assume defaults; show empty or `0` until selected.

Search behavior:

- Search can run after the user submits counts.
- The system returns 10 candidates when the application catalog contains at least 10 usable templates.
- If exact matches are fewer than 10, closest matches fill the remaining slots.
- Results are ranked by backend match score; frontend does not reorder.

Candidate card content:

- Preview image or rendered matrix.
- Template label.
- Environment count summary.
- Match indicator:
  - `Coincidencia exacta`
  - `Muy parecido`
  - `Cercano`
- Short explanation, for example: `Mismos dormitorios y banos, difiere en cochera.`
- CTA: `Usar este ejemplo`

Self-serve layout:

- Show 2-column result cards on desktop with larger previews.
- Include a short note: `Despues vas a poder corregir paredes, puertas y nombres.`

Assisted-sales layout:

- Denser grid.
- Keep counts and filters visible while scrolling results.
- Show match details in compact text.

Empty and low-catalog states:

- If no candidates are returned, show `No encontramos ejemplos disponibles para esos datos.` with `Cambiar cantidades`.
- If fewer than 10 candidates are returned because the catalog has fewer than 10 usable templates, show the results and a non-blocking note. Do not block selection.

Materialization states:

- While selecting: `Preparando el ejemplo para revisar...`
- Success: source card status becomes `Listo para revisar`.
- Failure: keep the result selected visually and show retry plus change search actions.

### Plan Validation

Objective: validate and correct one floor at a time while making floor identity impossible to miss.

Primary action:

- `Continue to room names` only after every floor is review-ready and no floor has visible blocking errors.

Desktop layout:

- Matrix workspace remains the hero.
- Floor switcher sits above the matrix.
- Side panel shows active floor title, checklist, save status, and CTA.
- Original upload preview is shown for upload floors.
- Template floors show template preview/label instead of upload preview.
- Drawn floors keep drawing tools and the drawn sub-step guidance.

Floor switcher behavior:

- Show all configured floors.
- Each floor tab/card shows status: `Pendiente`, `Procesando`, `Revisar`, `Con errores`, `Completa`.
- Switching floors loads that floor's review bundle and patches.
- Unsaved local changes should autosave before or during switch. If autosave failed, keep the user on the current floor and show recovery.

Coordinates:

- Corrections apply only to the active floor.
- Matrix markers, room overlays, patches, and error cells are keyed by active floor.
- Do not render another floor's patches while the active floor changes.

Self-serve guidance:

- Explain that each floor is reviewed separately.
- Use visual guidance card for comparing plan interpretation vs source.

Assisted-sales guidance:

- Keep help collapsed.
- Emphasize completion status and keyboard-friendly switching.

### Room Naming

Objective: collect customer-facing room names per floor.

Primary action:

- `Continue to main door` after every required room on every floor has a valid name.

Layout:

- Left/main: active floor matrix with selected room highlight.
- Right: room name list for active floor, validation messages, floor completion checklist.
- Floor switcher remains visible above the matrix or room list.

Behavior:

- Selecting a room in the list highlights it on the active floor matrix.
- Switching floor updates the room list and selected highlight.
- Duplicate names are blocked per floor. Cross-floor duplicates are allowed only if display labels include floor context in downstream proposal views.
- Autosave is per floor.

Recommended display for downstream clarity:

- In review and proposal UI, show room label plus floor when needed: `Dormitorio principal, Planta 1`.
- Do not force the user to type floor names into room names.

Errors:

- `Este ambiente necesita un nombre para continuar.`
- `Ya usaste ese nombre en esta planta.`
- `No pudimos guardar los nombres de {floor_label}.`

### Main Entry

Objective: select one main entry for the whole installation.

Primary action:

- `Continue to panel location` once one valid main entry is saved.

Behavior:

- The floor switcher is available because the main entry might be on any floor.
- Only one main entry exists across the installation.
- If the user selects a main entry on a different floor, replace the previous one after confirmation.
- The side panel must show the selected floor and cell, for example: `Entrada principal: Planta baja`.

Self-serve copy:

- `Marca la puerta por donde normalmente se entra a la vivienda.`

Assisted-sales copy:

- `Selecciona entrada principal de la instalacion.`

### Alarm Panel Location

Objective: place the global alarm panel on the main floor.

Primary action:

- `Generate diagnosis` after panel location and criteria are saved.

Behavior:

- Default active floor is the main floor.
- Non-main floors appear in the floor switcher as view-only.
- If the user selects a non-main floor, show the matrix but disable placement with a message: `El panel global se coloca en {main_floor_label}.`
- The side panel includes router/electric criterion confirmation if required by current flow.
- One panel location is saved for the whole installation.

Errors:

- `Elegi una ubicacion para el panel en la planta principal.`
- `Confirma que hay energia disponible en esa ubicacion.`
- `El panel no puede colocarse en una planta secundaria.`

### Risk

Objective: show whole-installation risk while preserving required per-floor visual inspection.

Primary action:

- `View protection plan`

Layout:

- Summary panel explains the installation-level diagnosis.
- Floor switcher is required for multi-floor projects.
- Matrix area shows the active floor's risk overlay.
- Each configured floor must have its own risk visualization payload.

Failure state:

- If per-floor risk visualization is missing for any configured floor, block continuation and show the affected floor.
- Do not use a project-level-only textual summary as the v1 multi-floor fallback.
- Error copy: `No pudimos generar la vista de riesgo para {floor_label}. Reintenta el procesamiento de esa planta.`

### Proposals

Objective: compare whole-home packages and inspect device placement by floor.

Primary action:

- `Select package` for the chosen project-level proposal.

Desktop layout:

- Top or side: proposal package cards with aggregated device counts.
- Main: active floor matrix with devices for that floor only.
- Device list: filtered to active floor.
- Summary: global hub devices called out once.

Behavior:

- Proposal cards are not floor-specific.
- Floor switcher filters placement preview and device rows.
- Device rows include floor label when shown in whole-home lists.
- Hub devices appear only on the main floor.
- Sensor counts are aggregated across all floors.
- Selecting a package remains project-level.

Copy:

- `Esta propuesta cubre toda la vivienda. Podes revisar la ubicacion de dispositivos por planta.`
- `Panel, teclado y sirenas se calculan una sola vez para la instalacion.`

Errors:

- `Todavia falta aprobar {floor_label}.`
- `No pudimos generar la propuesta completa. Revisa las plantas pendientes.`
- `No hay vista de dispositivos para {floor_label}.`

### Price, Checkout, Confirmation

Objective: keep conversion project-level and avoid reintroducing per-floor choice.

Price:

- Show package price for the full installation.
- Line items use aggregated quantities.
- Include a compact floor summary for multi-floor projects: `3 plantas configuradas`.

Checkout:

- Self-serve remains payment or manual demo checkout.
- Assisted sales remains checkout link generation.
- Do not ask the user to choose floors again.

Confirmation:

- Confirm the selected package and whole-home installation.
- Optional summary: configured floors and selected source type per floor.

## Component Plan

### New Components

`FloorSetupStep`

- Owns floor count, floor cards, completion gating, and primary setup CTA.
- Replaces or wraps current `UploadStep`.
- Delegates source-specific UI to `FloorSourceSelector`.

`FloorSourceSelector`

- Renders source choices and source-specific body for one floor.
- Handles upload, draw preset, and template entry states.
- Does not own project-level continuation.

`TemplateFloorplanSelector`

- Renders environment count form, candidate results, candidate detail, and selection states.
- Calls template search/select APIs.
- Returns selected template status to the floor card.

`FloorReviewSwitcher`

- Shared switcher for validation, room naming, main entry, panel placement, risk, and proposal views.
- Shows floor label, source type, status, and blocking state.
- Emits active floor changes and announces changes to assistive tech.

`FloorRiskMatrix`

- Wraps `MatrixViewport` for floor-scoped risk overlays.
- Accepts active floor bundle, risk overlay payload, selected risk item, and missing/error labels.
- Never renders another floor's risk overlay on the active floor.

`FloorProposalMatrix`

- Wraps `MatrixViewport` for proposal device filtering by active floor.
- Accepts active floor bundle, floor-scoped devices, selected device, and empty/error labels.

### Existing Components To Update

`PlanJourney`

- Continue to own journey-level state and refresh.
- Derive active floor from project response or first incomplete floor.
- Pass active floor identity to floor-aware steps.
- Avoid adding deeply nested source logic directly into the main component; extract before the file grows further.

`MatrixViewport`

- Keep rendering one matrix.
- Add optional floor-aware `ariaLabel` patterns and selected floor context.
- Ensure device markers can be filtered upstream by `floor_id`.
- Ensure risk overlays can be filtered upstream by `floor_id`.

`WizardShell`

- Keep top-level stepper stable.
- Allow the floorplan step label to read as `Floorplan setup` while preserving step id `upload`.

`VisualGuidanceController`

- Add guidance entries for floor count, template selection, floor switcher, per-floor risk, and proposal floor filter.
- Preserve current behavior: self-serve visible/available by default, assisted sales collapsed.

## Frontend Contract Expectations

The UX assumes the frontend receives project-level floor data similar to the TA proposal:

- `Project.floor_count`
- `Project.floors`
- `Project.active_floor_id`
- `ProjectFloor.floor_id`
- `ProjectFloor.floor_index`
- `ProjectFloor.label`
- `ProjectFloor.source_type`
- `ProjectFloor.status`
- `ProjectFloor.is_main_floor`
- `ProjectFloor.template_id`
- floor-scoped upload/run/review summaries

The UX assumes floor-scoped API operations exist for:

- Setting floor count and main floor.
- Uploading a file for a floor.
- Starting a planner run for a floor.
- Creating or saving a drawn floor for a floor.
- Searching template candidates.
- Selecting/materializing a template for a floor.
- Loading, saving, and approving review for a floor.
- Loading floor-specific risk visualization.

The UX assumes project-level API operations remain for:

- Risk generation.
- Proposal generation.
- Proposal selection.
- Price snapshot.
- Checkout.

## Visual Guidance

Add visual guidance for these new moments:

- Floor count: explains that the project is one alarm installation with up to three floors.
- Per-floor source setup: explains upload vs draw vs example.
- Template gallery: explains matching and that templates can be corrected later.
- Floor switcher: explains that edits apply only to the active floor.
- Per-floor risk: explains that the diagnosis is whole-home but the visual overlay is inspected one floor at a time.
- Proposal floor filter: explains whole-home counts vs per-floor placement.

Mode behavior:

- `self_serve`: inline `VisualGuidanceCard` with static poster visible and motion on demand.
- `assisted_sales`: collapsed `VisualGuidanceDrawer` opened from the step header or local help button.

Motion rules:

- No animated GIF or coded animation starts on first render except low-motion processing status.
- Reduced-motion users get static fallback and text summary.
- Motion must stop on step or floor change.

## Accessibility Requirements

Floor controls:

- Floor switcher must be keyboard navigable.
- Use button, tablist, or radio semantics consistently.
- Active floor must have `aria-current` or `aria-selected` depending on chosen pattern.
- Floor completion state must be announced as text.

Source controls:

- Source selector must be semantic, not clickable cards only.
- Each source option needs a visible label and short description.
- Disabled states need a reason.

Template form:

- Numeric fields need explicit labels.
- Errors must be associated with fields.
- Candidate cards need accessible names including label and match quality.
- Preview images need alt text that describes the floorplan at a useful level.

Matrix interactions:

- Active floor label must be included in matrix `aria-label`.
- Marker placement mode must announce what the next click does.
- Device highlight buttons must announce floor and device label.
- Risk overlay controls must announce floor and risk label.

Dynamic state:

- Processing, reprocessing, autosave, floor switch, template materialization, risk generation, and proposal generation need screen-reader status text.
- Do not rely on color alone for status, match quality, risk, or floor completion.

Focus:

- When a floor switch happens, move focus only if the user action implies navigation. Otherwise preserve focus and announce the new floor.
- When selecting a template succeeds, return focus to the floor card status or next incomplete floor.
- When blocked continuation occurs, focus the first incomplete floor card or first blocking message.
- When reprocessing starts, move focus to the processing status for that floor.

## Analytics

Events should never block the journey.

Recommended events:

- `web_floor_count_selected`
  - Properties: `project_id`, `entry_context`, `floor_count`, `main_floor_index`
- `web_floor_source_selected`
  - Properties: `project_id`, `entry_context`, `floor_id`, `floor_index`, `source_type`
- `web_template_floorplan_searched`
  - Properties: `project_id`, `entry_context`, `floor_id`, count fields, `result_count`
- `web_template_floorplan_selected`
  - Properties: `project_id`, `entry_context`, `floor_id`, `template_id`, `match_quality`, `rank`
- `web_floor_review_switched`
  - Properties: `project_id`, `entry_context`, `from_floor_id`, `to_floor_id`, `step`
- `web_multifloor_continue_blocked`
  - Properties: `project_id`, `entry_context`, `step`, `blocking_floor_ids`, `blocking_reasons`
- `web_floor_review_approved`
  - Properties: `project_id`, `entry_context`, `floor_id`, `floor_index`, `source_type`
- `web_floor_reprocessing_started`
  - Properties: `project_id`, `entry_context`, `floor_id`, `floor_index`, `previous_source_type`, `new_source_type`
- `web_risk_floor_viewed`
  - Properties: `project_id`, `entry_context`, `floor_id`, `floor_index`
- `web_proposal_floor_filter_changed`
  - Properties: `project_id`, `entry_context`, `proposal_id`, `floor_id`, `floor_index`

Existing upload/draw/proposal events should add `floor_id`, `floor_index`, and `source_type` when available.

## Acceptance Criteria

### Floor Setup

- Given the user is on the floorplan setup step, when they choose 1, 2, or 3 floors, then the UI renders exactly that number of floor setup cards.
- Given a value below 1 or above 3 reaches the UI through stale state or API response, when the floorplan setup renders, then the UI rejects it, shows a recovery message, and does not let the user continue.
- Given the user attempts to continue with an incomplete floor, when they press the primary CTA, then continuation is blocked and the incomplete floor is identified.
- Given a single-floor user chooses upload or draw, when the source is ready, then the journey continues to the same validation behavior as today.
- Given a multi-floor user configures floors with different sources, when all floors are ready, then the journey continues to plan validation.
- Given a floor has processed results, when the user changes the source or selected floorplan, then the UI confirms that a new processing run will replace downstream results.
- Given reprocessing starts, when old risk/proposal/price state exists, then the UI does not show it as current.

### Template Selection

- Given the user chooses example source for a floor, when they enter room counts and search, then the UI shows ranked candidate examples returned by the backend.
- Given the backend returns 10 candidates, when results render, then each candidate shows preview, label, environment summary, and match indicator.
- Given fewer than 10 exact matches exist, when closest matches are returned, then the UI explains why non-exact matches are shown.
- Given the user selects a candidate, when materialization succeeds, then the floor is marked ready for review.
- Given materialization fails, when the error appears, then the user can retry selection or change counts.

### Floor-Aware Review

- Given a 2-floor or 3-floor project, when the user switches active floor in plan validation, then only that floor's matrix, patches, markers, and errors are shown.
- Given the user edits floor 2, when they switch back to floor 1, then floor 1 corrections are unchanged.
- Given one floor has blocking errors, when the user tries to continue, then the UI blocks continuation and points to that floor.
- Given autosave fails before a floor switch, when the user attempts to switch, then the UI keeps the user on the current floor and shows recovery.

### Room Naming

- Given rooms exist on multiple floors, when the user names rooms on one floor, then names are saved only for that floor.
- Given duplicate names exist within a floor, when the user tries to continue, then the UI blocks continuation for that floor.
- Given the same room name appears on different floors, when proposal device labels are shown, then floor context is available where needed.

### Main Entry And Panel

- Given the main entry can be on any configured floor, when the user selects it, then the saved selection includes floor identity.
- Given the alarm panel step opens, when a main floor exists, then the main floor is active by default.
- Given the user views a non-main floor during panel placement, when they try to place the panel, then placement is disabled with a clear reason.
- Given panel location and criteria are complete, when the user continues, then the journey can generate diagnosis.

### Proposal

- Given all floors are approved, when proposal generation completes, then package cards show whole-installation device counts.
- Given a proposal has devices on multiple floors, when the user switches floor filters, then the matrix and device list show only active-floor placements.
- Given global hub devices are present, when proposal devices are shown, then no more than one panel, one keyboard, one indoor siren, and one outdoor siren are represented.
- Given sensors are placed on multiple floors, when counts are shown, then sensor quantities are aggregated.

### Risk

- Given risk generation completes for a multi-floor project, when the user opens the risk step, then the floor switcher is available.
- Given the user switches floors in the risk step, when a floor is active, then only that floor's risk visualization is shown on the matrix.
- Given risk visualization is missing for any configured floor, when the user tries to continue, then continuation is blocked and the affected floor is identified.

### Mode Behavior

- Given the project is `self_serve`, when the user enters new multi-floor screens, then inline guidance is visible or immediately available.
- Given the project is `assisted_sales`, when the user enters new multi-floor screens, then controls are compact and guidance is collapsed by default.
- Given visual guidance uses motion, when reduced motion is enabled, then static fallback and text summary are used.

## Implementation Slices

1. Add floor-aware project contract to the frontend.

   Update `types.ts`, `api.ts`, and `flow.ts` to understand `floor_count`, `floors`, active floor, floor statuses, and floor-scoped endpoint calls while preserving legacy single-floor fields.

2. Extract floor setup from `UploadStep`.

   Introduce `FloorSetupStep`, `FloorSourceSelector`, and the source-specific upload/draw bodies. Keep single-floor upload/draw behavior visually close to the current path.

3. Add template selector.

   Implement `TemplateFloorplanSelector`, room-count form, candidate cards, match indicators, materialization loading, and failure recovery.

4. Add shared floor switcher.

   Implement `FloorReviewSwitcher` and integrate it into plan validation, room naming, main entry, alarm panel location, and proposal preview.

5. Floor-scope review interactions.

   Update review loading, autosave, drawn-grid save, room naming, marker placement, and approval to call floor-scoped APIs and update only the active floor.

6. Proposal floor filtering.

   Update proposal preview to show aggregated package cards with floor-filtered matrix/device lists through `FloorProposalMatrix`.

7. Per-floor risk visualization.

   Update risk generation UI to require floor-aware risk artifacts and render them through `FloorRiskMatrix` and `FloorReviewSwitcher`.

8. Reprocessing UX.

   Add confirmation, processing state, stale-state hiding, and recovery copy for changing a floor source after processed results exist.

9. Visual guidance, accessibility, and analytics.

   Add guidance manifest entries, reduced-motion behavior, keyboard/focus handling, screen-reader status, and analytics events.

10. Regression and QA pass.

   Verify single-floor upload, single-floor draw, single-floor template, 2-floor mixed sources, incomplete-floor blockers, floor-isolated edits, per-floor risk overlays, reprocessing invalidation, and proposal global hub caps.

## UX Risks

- The floor setup step can become dense if all floors expand at once. Default to one expanded floor at a time on mobile and consider auto-collapsing completed floors.
- Template quality directly affects trust. Candidate cards must explain closeness without overselling accuracy.
- Floor switching during autosave can cause perceived data loss. The UI needs explicit save state and switch recovery.
- Proposal cards can be misunderstood as per-floor packages. Keep package selection whole-home and floor filtering strictly in the placement preview.
- Hub-device global policy is a business rule, not a visual preference. The proposal UI must call it out once and avoid duplicate hub rows by floor.
- Per-floor risk visualization is required for v1. Missing floor risk artifacts should block continuation instead of falling back to project-level-only copy.
- Reprocessing can confuse users if old approvals or proposal prices remain visible. Hide or mark stale downstream state immediately after a floor changes.

## Handoff Notes

- Treat current single-floor behavior as the regression baseline.
- Keep `MatrixViewport` single-floor and feed it the active floor data.
- Avoid adding new top-level wizard steps for each floor.
- Do not make the frontend infer template match ordering; use backend rank.
- Do not let client-only validation be the source of truth for floor count, source completeness, review approval, or global hub caps.
- Do not fetch floorplan examples directly from external web catalogs at runtime. Use backend-ranked templates from the application catalog.
- If backend artifacts for per-floor risk are not ready, multi-floor v1 is not ready.
