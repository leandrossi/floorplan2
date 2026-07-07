# Business Analyst Handoff: Floorplan Examples And Multi-Floor Support

## Problem Statement

The current floorplan journey supports two entry paths: uploading a plan file or manually drawing a plan. Users who do not have a floorplan still face high friction because drawing a home from scratch is time-consuming and error-prone.

The business needs a third path: the user answers how many residential environments the home has, then receives 10 example floorplans with similar characteristics and selects the closest one.

The business also needs support for homes with more than one floor, limited to 3 total floors. The installation must be treated as one alarm installation with one global panel, not one independent installation per floor.

## Users And Jobs

- End customer: wants to get an alarm recommendation even when they do not have a floorplan file and do not want to draw one manually.
- Sales-assisted user: wants to quickly help a customer choose the closest floorplan and produce a proposal with less manual correction.
- Installer / operations user: needs the proposal to represent all floors while keeping one global control panel for the home.

## Confirmed Product Decisions

- The third floorplan entry path will use a curated catalog of floorplan templates versioned in the repository.
- The curated catalog may be researched from web sources, but usable templates must be imported, reviewed, and controlled by this product before use.
- The implementation should persist the curated catalog in the application database, with deterministic seed/import data owned by the repository.
- The system must not depend on runtime calls to external floorplan catalogs.
- The system will not generate arbitrary new floorplans procedurally for this feature slice.
- Multi-floor homes support 1, 2, or 3 floors only.
- Each floor can independently use one of the three source types: uploaded file, manual drawing, or curated example.
- The room-count selector for examples uses this residential MVP taxonomy:
  - Dormitorios
  - Banos
  - Cocina
  - Living / comedor
  - Lavadero
  - Cochera
  - Oficina / escritorio
- The whole installation has one global panel, one keyboard, one indoor siren, and one outdoor siren.
- Those global hub devices are placed on the main floor.
- Initial multi-floor implementation only needs to support new projects. Existing projects do not need to be migrated into the new multi-floor setup flow.
- Once a client has selected a floorplan source and received processed results for that floor, any modification to that floorplan requires a new processing run.
- Risk visualization must be available per floor for the first multi-floor release.
- If the main-floor planner output does not contain required global hub placements, the backend may deterministically move or synthesize those hub placements onto the main floor and must record the decision for support/debugging.

## In Scope

- Add a third floorplan entry option based on curated examples.
- Let the user enter room/environment counts and receive 10 matching or closest floorplan examples.
- Let the user select one example and continue into the same validation flow used by existing floorplan sources.
- Add floor count selection with a hard limit of 1 to 3 floors.
- Let each floor choose its own source type: file, draw, or example.
- Validate and review each floor separately.
- Preserve floor-specific coordinates for matrices, rooms, and devices.
- Generate one aggregated installation proposal across all floors.
- Keep only one global set of hub devices for the whole installation.
- Preserve existing single-floor upload and draw behavior.

## Out Of Scope

- More than 3 floors.
- Procedural or AI-generated floorplan creation.
- Runtime import of external template catalogs.
- Runtime fetching from web floorplan catalogs.
- Migrating existing in-progress projects into the new multi-floor setup flow.
- RF range, cable length, repeater/extender calculation, or connectivity modeling between floors.
- Multiple panels.
- Multiple keyboards or sirens by floor.
- Commercial/non-residential room taxonomy beyond the confirmed MVP residential list.

## Functional Requirements

### Floor Count

- The user must be able to select the number of floors before completing floorplan setup.
- Valid floor count values are 1, 2, and 3.
- The frontend and backend must reject values below 1 or above 3.
- A single-floor project must behave the same as the current journey unless the user chooses the new example path.

### Per-Floor Source Selection

- For each floor, the user must choose one source type:
  - Upload file
  - Draw manually
  - Choose example
- Each floor must store its selected source independently.
- The user must be able to complete setup only after every configured floor has a valid source.
- The UI must clearly show which floor is being configured or reviewed.
- If a user modifies a floor source after processed results exist, the system must start a new processing run for that floor and invalidate stale downstream review, risk, proposal, and pricing state as needed.

### Curated Example Selection

- The user must be able to enter quantities for the MVP residential environments.
- The system must return 10 floorplan examples.
- If there are not 10 exact matches, the system must return the closest examples ranked by match quality.
- Each example must show enough information for comparison:
  - Preview image or rendered matrix
  - Floorplan name or label
  - Environment count summary
  - Match indicator or explanation
- Selecting an example must create a valid floor review bundle for that floor.
- A selected example must enter the same plan validation flow as other floorplan sources.

### Plan Validation

- The user must validate each floor separately.
- Corrections must apply only to the active floor.
- Room naming must be floor-aware.
- Main entry must be selected for the installation.
- The alarm panel location must be selected on the main floor.
- The UI must not mix coordinates across floors.

### Proposal Calculation

- The system must calculate devices for all floors in the project.
- Sensor devices must be aggregated across floors.
- Device placements must include a floor identifier.
- Proposal device counts must reflect the full installation.
- Hub devices must be global:
  - `panel` max quantity: 1
  - `keyboard` max quantity: 1
  - `siren_indoor` max quantity: 1
  - `siren_outdoor` max quantity: 1
- Pricing must use the aggregated device counts.
- Required hub devices must be placed on the main floor. If aggregation needs to move or synthesize a hub placement, that decision must be deterministic and inspectable.

### Risk Visualization

- The system must generate or expose risk visualization per configured floor.
- The UI must let users inspect risk overlays for each floor separately.
- The UI must not imply that all floors are visible on one matrix.
- Proposal generation must not continue from a partial multi-floor risk result unless the backend explicitly marks the missing floor as non-blocking.

## Non-Functional Requirements

- Existing single-floor upload and draw flows must remain backward compatible.
- The curated template catalog must be deterministic, versioned, and controlled by the application after import.
- External web catalogs may be used as research or seed input only after source/license review.
- Template matching must be deterministic for the same input counts and catalog version.
- Backend validation must enforce floor limits and source completeness, not only frontend validation.
- Proposal output must remain inspectable by floor so support, sales, or installers can explain where devices are placed.
- Failure in one floor's setup or review must not silently produce a partial whole-home proposal.
- Stale reviews, risks, proposals, and prices must not remain valid after a floor is reprocessed.

## Acceptance Criteria

### Example Path

- Given a user has no floorplan, when they choose the example path and enter room counts, then the system shows 10 candidate floorplans.
- Given fewer than 10 exact matches exist, when the user searches by room counts, then the system fills remaining slots with closest matches.
- Given the user selects an example, when they continue, then the selected example opens in plan validation.
- Given the user validates a selected example, when they continue, then room naming, main entry, panel placement, risk, proposal, price, and checkout remain reachable.

### Multi-Floor Setup

- Given the user selects 1, 2, or 3 floors, when they configure each floor, then each floor can independently use upload, draw, or example.
- Given the user attempts to configure 4 floors, when the request reaches frontend or backend validation, then it is rejected.
- Given one floor is incomplete, when the user tries to continue to validation or proposal, then the system blocks continuation and identifies the incomplete floor.

### Review And Coordinates

- Given a 2-floor or 3-floor project, when the user edits floor 2, then no corrections are applied to floor 1 or floor 3.
- Given devices are displayed on a proposal, when the user switches floors, then only devices for that floor are shown on that floor's matrix.
- Given room names are entered, when saved, then each room name remains associated with the correct floor.

### One Global Panel

- Given a 2-floor or 3-floor project, when proposal generation completes, then the generated device counts contain no more than one panel.
- Given proposal generation completes, then the generated device counts contain no more than one keyboard, one indoor siren, and one outdoor siren.
- Given hub devices are missing from the main-floor planner output, when proposal generation completes, then any synthesized or moved hub placements are on the main floor and recorded in proposal metadata.
- Given sensors are required on multiple floors, when proposal generation completes, then sensor counts are summed across all floors.
- Given pricing is calculated, when the selected proposal is priced, then pricing uses aggregated whole-installation device counts.

### Per-Floor Risk

- Given a 2-floor or 3-floor project, when risk generation completes, then each configured floor has its own risk visualization or an explicit backend error.
- Given the user switches floors in risk review, when a floor is active, then only that floor's risk overlay is shown on that floor's matrix.

### Reprocessing

- Given a floor has processed results, when the user changes the source or floorplan for that floor, then the system starts a new processing run for that floor.
- Given a floor is reprocessed, when old downstream state exists, then stale review, risk, proposal, and pricing state cannot be used as the current result.

### Regression

- Given an existing single-floor upload flow, when the user uploads a valid plan, then the current upload-to-validation journey still works.
- Given an existing single-floor draw flow, when the user starts from a blank canvas, then the current draw-to-validation journey still works.

## Success Metrics

- Example path adoption: percentage of users choosing curated examples when they do not upload a file.
- Setup completion rate: percentage of users who reach plan validation after starting floorplan setup.
- Drawing avoidance: percentage reduction in users choosing manual drawing when examples are available.
- Proposal completion rate: percentage of example-path projects that reach generated proposal.
- Correction burden: average number of plan corrections per example-path project.
- Multi-floor usage: percentage of projects configured with 2 or 3 floors.
- Proposal integrity: count of generated multi-floor proposals with more than one panel, keyboard, indoor siren, or outdoor siren must be zero.

## Risks And Assumptions

- Risk: template quality directly affects user trust. A weak catalog can increase corrections or wrong proposal confidence.
- Risk: multi-floor touches data contracts, review UI, proposal generation, pricing, and device rendering.
- Risk: running the current single-floor planner independently per floor could duplicate hub devices unless explicitly merged and filtered.
- Risk: floor-specific coordinates must remain isolated; otherwise devices may render on the wrong floor.
- Risk: the current planner does not model RF range, cable length, stairs, or vertical connectivity.
- Risk: web-sourced catalog data may have licensing, quality, or normalization issues before it can be imported into the application catalog.
- Risk: per-floor risk visualization expands the backend artifact contract beyond a project-level diagnosis.
- Risk: reprocessing a floor can leave stale downstream data unless invalidation is explicit.
- Risk: synthesized hub placements must be explainable and deterministic, or support/debugging will be difficult.
- Assumption: each floor can be represented as an independent 2D matrix for this feature slice.
- Assumption: the main floor is the floor where global panel, keyboard, and sirens are placed.
- Assumption: the curated catalog will include enough templates to always return 10 ranked examples for common residential inputs.
- Assumption: initial multi-floor support applies to new projects only.

## Resolved Questions

No blocking business questions remain for this feature definition.

Resolved implementation decisions:

- The catalog is persisted and controlled by the application after import; there is no runtime external catalog dependency.
- Existing projects do not need to be migrated into the new multi-floor flow.
- Floorplan changes after processed results require a new processing run.
- Risk visualization is required per floor.
- Hub placement synthesis/movement is allowed only when deterministic, main-floor scoped, and recorded.
- Default floor labels are `Planta baja`, `Planta 1`, and `Planta 2`.

## Handoff Notes For Technical Agent

- Treat the current single-floor flow as the compatibility baseline.
- Prefer keeping the existing planner engine single-floor and adding a multi-floor orchestration layer above it.
- Treat curated examples as a third `pipeline_version`, likely `template`, converging into the same review bundle contract used by upload and draw.
- Ensure all new backend validations are server-side enforced, especially the 3-floor limit and global hub-device policy.
- Make stale downstream state invalidation part of floor reprocessing, not a frontend-only convention.
- Add per-floor risk artifacts instead of relying on a project-level-only visualization.
