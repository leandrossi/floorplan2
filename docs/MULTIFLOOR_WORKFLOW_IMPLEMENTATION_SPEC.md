# Multi-floor workflow — implementation specification

Date: 2026-07-01

Status: **ready for implementation**

Audience: `implementation-engineer`, `frontend-ux-engineer`, `qa-test-engineer`

Related:

- `docs/BA_FLOORPLAN_SOURCE_FLOW_REDESIGN.md`
- `docs/TA_FLOORPLAN_SOURCE_FLOW_REDESIGN.md`
- `docs/UX_FLOORPLAN_SOURCE_FLOW_REDESIGN.md`
- `docs/BA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` (older; per-floor mixed source **superseded** by decisions below)

---

## 1. Stakeholder decisions (resolved)

These questions were blocking implementation. Answers are final for this slice.

| Question | Decision |
|----------|----------|
| **Global vs per-floor source?** | **Global method** — user picks one of upload / draw / catalog once for the whole home. No mixed sources per floor in this slice. Configuration still proceeds **floor by floor** within that method. |
| **When does Roboflow run for N>1?** | **After all floors are configured** — collect every floor’s source first, then run Roboflow (upload + catalog paths) in a batch step. Do **not** trigger Roboflow immediately on each individual upload while other floors are pending. |
| **Draw: setup vs validation?** | **Full draw for all floors in setup** before continue. Drawing must not be deferred only to `plan-validation`. UX must make floor-by-floor drawing simple (tabs + clear progress). |
| **Catalog: multi-floor search?** | **Keep current model** — one search with `floor_profiles[]`, one select assigns all floors from one CubiCasa sample. Stacked room-count sections per floor (no per-floor catalog pick). |

### Assumptions carried forward

- Floor count 1–3 only; ground floor index 0 is main floor unless product changes later.
- CubiCasa catalog uses `global_source_type=generated`; similar-match fallback when no exact match (`coverage_status=similar`).
- Upper floors (index ≥ 1) expose bedroom / bathroom / office only in UI; hidden keys sent as `0` in payload; matcher compares floor-scoped keys (see `catalogFloorProfiles.ts` + `cubicasa_dataset_poc.py`).
- Draw path does **not** use Roboflow; batch validates drawn grids exist per floor.
- Single-floor (N=1) may keep auto-advance after processing for parity with today.

---

## 2. Problem statement

Multi-floor setup (`FloorSetupStep`) is implemented but **does not match the intended workflow**:

1. Users configure floors floor-by-floor, but status chips expose raw enums (`pending_source`, `source_configured`) and imply readiness before Roboflow/drawing is done.
2. **Upload / catalog:** Roboflow is correctly deferred to `POST /floors/process-batch`, but the UI does not explain the two phases (configure all → analyze all) and failures are opaque.
3. **Draw:** Canvas prep marks floors `source_configured` without requiring drawn content; actual drawing lives in `plan-validation` — **contradicts** the decision to complete all drawing in setup.
4. **Catalog:** Matcher + similar fallback were fixed in code; UI must surface similar results clearly.
5. **Review step:** Planner polling uses `project.latest_planner_run` instead of per-floor runs when switching tabs.

---

## 3. Target user flow

### Phase A — Floor count (always first)

```
Enter upload step
  → "How many floors does your home have?" [1] [2] [3]
  → Continue → PUT /floors
```

- Default: **1**
- No method tabs until floor count is persisted.

### Phase B — Method (global, one choice)

```
  → "How do you want to add your floorplans?"
  → [Upload file or photo] [Draw from scratch] [Floor plan catalog]
  → PATCH /floors/source (sets global_source_type for all floors)
```

- All three methods use the same segmented control styling.
- User chooses **one** method; no per-floor method picker.

### Phase C — Configure every floor (floor by floor)

User completes floors in any order. UI shows a **floor switcher** and a **completion checklist** (`N of N floors done`).

#### C1 — Upload (`global_source_type=upload`)

For each floor tab:

1. Choose file → `POST .../floors/{floor_id}/floorplan-uploads`
2. Floor → `source_configured` (file saved, **not** analyzed yet)

When **all** floors `source_configured`:

3. CTA: **Analyze floorplans** (or **Continue to review the plan**)
4. `POST .../floors/process-batch` → Roboflow per floor (sequential)
5. All floors → `ready_for_review` → navigate to `plan-validation`

#### C2 — Catalog (`global_source_type=generated`)

1. Stacked sections: Ground floor (8 room types), upper floors (bedroom / bathroom / office)
2. Single **Search** → `POST .../generated-floorplans` with `floor_profiles[]`
3. Results: exact and/or **similar** (`coverage_status=similar`)
4. **Use this plan** → creates upload per floor from CubiCasa F1…FN PNGs → all floors `source_configured`
5. When all configured → same batch CTA → Roboflow per floor → `ready_for_review`

No floor tabs during catalog count entry; floor switcher hidden until review (or drives active count section only via stacked layout).

#### C3 — Draw (`global_source_type=drawn`)

For each floor tab (floor by floor):

1. Canvas preset (global: small / medium / large)
2. **Prepare canvas** → `POST .../drawn-floorplan` (blank struct)
3. **Draw this floor** — inline draw workspace in setup (reuse `MatrixViewport` / draw sub-steps from `ReviewStep`)
4. Save grid → `PUT .../drawn-floorplan/grid` per floor
5. Floor → `source_configured` only when grid has minimum drawn content (see §6)
6. Repeat for every floor

When **all** floors drawn and saved:

7. CTA: **Continue to review the plan** → `POST .../floors/process-batch` (drawn validation only, no Roboflow)
8. All floors → `ready_for_review` → `plan-validation` for correction/approval only (not primary drawing)

### Phase D — Plan validation (N ≥ 1)

- Per-floor switcher on all review substeps.
- Upload/catalog: Roboflow output already present; user adjusts detections.
- Draw: grids already drawn in setup; validation is confirm/patch/approve.
- Main entry + alarm panel on main floor per existing rules.

---

## 4. State machine

### Floor statuses (product-facing)

| Internal status | User-facing label | Meaning |
|-----------------|-------------------|---------|
| `pending_source` | Needs setup | No file / catalog / draw for this floor |
| `source_configured` | Ready to analyze | Upload saved or catalog assigned or draw saved; **Roboflow not run** (upload/catalog) |
| `processing` *(new, recommended)* | Analyzing… | Batch or per-floor Roboflow in progress |
| `ready_for_review` | Ready | Roboflow succeeded (upload/catalog) or draw validated |
| `approved` | Approved | Post-validation |

### Project gating

| Condition | CTA enabled |
|-----------|-------------|
| Any floor `pending_source` | No batch / continue |
| All floors `source_configured` + upload/catalog | **Analyze floorplans** |
| All floors `source_configured` + draw (with valid grids) | **Continue to review the plan** |
| All floors `ready_for_review` | **Continue to review the plan** (if still on upload step) |

### Transitions

```
pending_source
  → source_configured     upload | catalog select | draw grid saved

source_configured (all floors)
  → processing            POST /floors/process-batch starts
  → ready_for_review      batch succeeds (per floor)

processing
  → ready_for_review      success
  → source_configured     batch failure (floor-specific error; successful floors may need re-run policy — see §8)
```

**N=1 exception:** `maybe_auto_process_single_floor` may still auto-run batch after last configure action.

---

## 5. API contract (unchanged endpoints, clarified semantics)

| Method | Endpoint | When |
|--------|----------|------|
| PUT | `/api/projects/{id}/floors` | Phase A |
| PATCH | `/api/projects/{id}/floors/source` | Phase B |
| POST | `.../floors/{floor_id}/floorplan-uploads` | Upload per floor |
| POST | `.../floors/{floor_id}/generated-floorplans` | Catalog search |
| POST | `.../generated-floorplans/{candidate_id}/select` | Catalog select (all floors) |
| POST | `.../floors/{floor_id}/drawn-floorplan` | Prepare canvas |
| PUT | `.../floors/{floor_id}/drawn-floorplan/grid` | Save drawn grid |
| POST | `.../floors/process-batch` | After **all** floors configured: Roboflow×N (upload/catalog) or drawn validation |
| GET | `.../floors/{floor_id}/review` | Per-floor review in validation |

### Catalog search payload

- `floor_profiles.length === project.floor_count`
- Ground floor: all 8 keys; upper floors: `dormitorios`, `banos`, `oficina_escritorio`; other keys `0`
- Response `coverage_status`: `full` | `partial` | `similar` | `none`
- `similar`: no exact match; return closest ranked candidates

### Batch behavior (`floor_batch_service.py`)

- **upload / generated:** `_process_upload_batch` — one Roboflow run per floor, sequential, fail-fast
- **drawn:** `_mark_drawn_batch_ready` — must verify **non-empty drawn grid** per floor (extend beyond blank canvas run)

---

## 6. Functional requirements

| ID | Requirement |
|----|-------------|
| FR-MF-01 | Floor count 1–3 before method selection. |
| FR-MF-02 | Global method applies to all floors. |
| FR-MF-03 | User configures each floor before batch processing. |
| FR-MF-04 | Upload: Roboflow runs only in `process-batch` after all uploads saved. |
| FR-MF-05 | Catalog: one multi-floor search + select; similar results when no exact match. |
| FR-MF-06 | Draw: complete drawing for **each** floor in setup before batch/continue. |
| FR-MF-07 | Floor `source_configured` for draw only when grid meets minimum content rule. |
| FR-MF-08 | Batch CTA disabled until every floor configured. |
| FR-MF-09 | Human-readable per-floor status in UI (not raw enums). |
| FR-MF-10 | `plan-validation` uses per-floor planner run / review when switching floors. |
| FR-MF-11 | N=1: preserve auto-advance to validation after processing when applicable. |

### Minimum drawn content (FR-MF-07)

Recommend: at least one interior cell painted (same threshold as `ReviewStep` draw readiness). Backend should reject empty grid on save or at batch validation.

---

## 7. UX specification

### Layout (`FloorSetupStep`)

```
[Phase A: floor count]  (if no floors)

[Phase B: method segmented]  (if floors && !global_source)

[Completion summary]  "2 of 3 floors configured"
[Floor switcher tabs with status]

[Active floor workspace]
  upload:   file picker
  catalog:  stacked room counts + search + results (not per-tab)
  draw:     preset + prepare + INLINE draw matrix

[Primary CTA]
  upload/catalog: "Analyze floorplans" (all source_configured)
  draw:           "Continue to review the plan" (all drawn)
  processing:     disabled + spinner

[Secondary: Search again] (catalog, after results)
```

### Copy matrix (EN)

| Key | Text |
|-----|------|
| Phase A title | How many floors does your home have? |
| Phase B title | How do you want to add your floorplans? |
| Floor status pending | Needs {method label} |
| Floor status configured | File saved / Plan selected / Drawing saved |
| Floor status processing | Analyzing… |
| Floor status ready | Ready |
| Batch CTA upload/catalog | Analyze floorplans |
| Batch CTA draw | Continue to review the plan |
| Batch in progress | Analyzing your floorplans… |
| Catalog similar | We couldn't find an exact match for those room counts. Here are similar plans. |
| Catalog exact partial | We found {n} exact plans. The catalog has limited options for this profile. |
| Catalog empty | We couldn't find a {N}-floor home matching those room counts. Try adjusting the numbers or upload your own plans. |
| Draw floor CTA | Draw {floor label} |
| Draw incomplete block | Finish drawing for {floor label} before continuing. |

### Draw-in-setup UX (new)

- Reuse draw sub-steps from `ReviewStep` (areas → walls → doors/windows) inside `FloorSetupStep` when `global_source=drawn` and floor has prepared canvas.
- Show compact step indicator: `Step 1 of 3` per floor.
- On floor tab change: autosave current grid if dirty.
- Visual checkmark on tab when floor draw passes minimum content rule.

### Accessibility

- Floor switcher: `role="tablist"`, tabs `aria-selected`, status text in tab label.
- Batch processing: `aria-live="polite"` on completion summary.
- Draw matrix: same keyboard/pointer patterns as `ReviewStep`.

---

## 8. Technical implementation map

### Current vs target gaps

| Area | Current | Target | Priority |
|------|---------|--------|----------|
| Draw location | Prep in setup; draw in `plan-validation` | Full draw in setup | **P0** |
| Draw gate | `source_configured` on blank canvas | Require saved non-empty grid | **P0** |
| Status UX | Raw `floor.status` in switcher | Mapped labels + checklist | **P0** |
| Batch UX | CTA says "Continue to review" | Distinguish analyze vs continue; show processing | **P1** |
| Review polling | `project.latest_planner_run` | `activeFloor.latest_planner_run` | **P1** |
| Floor `processing` | Not implemented | Set during batch (optional DB enum) | **P2** |
| Batch failure | All-or-nothing | Surface which floor failed; allow retry | **P1** |
| Catalog similar | Backend + basic UI done | Verify E2E + card explanations | **P1** |
| Async batch | Sync Roboflow in HTTP | Monitor timeouts; async job later | **P3** |

### Files to touch

| File | Changes |
|------|---------|
| `apps/web/src/components/journey/FloorSetupStep.tsx` | Draw workspace; completion checklist; CTA labels; processing state |
| `apps/web/src/components/journey/FloorSetupComponents.tsx` | `getStatusLabel`; optional `FloorSetupChecklist` |
| `apps/web/src/components/journey/GeneratedFloorplanForm.tsx` | Similar/exact messaging (mostly done) |
| `apps/web/src/components/journey/PlanJourney.tsx` | `ReviewStep`: per-floor planner poll; draw mode = edit not primary create for multifloor |
| `apps/web/src/components/journey/Journey.module.css` | Checklist, draw-in-setup layout, processing banner |
| `apps/api/app/services/floor_batch_service.py` | Drawn batch: validate non-empty grid |
| `apps/api/app/services/drawn_floorplan_service.py` | Optional: reject empty grid on PUT |
| `apps/api/app/services/floor_service.py` | Optional: `processing` status during batch |
| `apps/web/e2e/multifloor-template.spec.ts` | Draw path + batch analyze copy |
| `apps/web/src/components/journey/FloorSetupStep.test.tsx` | Draw gate, similar catalog, batch CTA |
| `apps/api/tests/test_floor_reprocessing.py` | Drawn batch with empty grid rejected |

### Suggested implementation phases

#### Phase 1 — Status + batch clarity (upload/catalog)

- Human status labels on floor tabs.
- Completion summary (`N of N`).
- Rename/disable CTA until all `source_configured`.
- Show processing spinner during `process-batch`.
- Map API errors to floor-specific messages.

**Exit:** 2-floor upload E2E passes with clear two-step UX.

#### Phase 2 — Draw in setup

- Extract shared draw panel from `ReviewStep` (component or hook).
- Embed in `FloorSetupStep` for active drawn floor.
- Gate `source_configured` on saved grid with content.
- Backend validation on batch.

**Exit:** 2-floor draw completes in setup; validation opens with grids pre-filled.

#### Phase 3 — Review hardening

- Per-floor planner polling in `ReviewStep`.
- Reset review bundle on floor tab change.
- Draw projects skip primary draw UI in validation (edit-only).

**Exit:** Switching floors in validation loads correct review per floor.

#### Phase 4 — Resilience

- Batch partial-failure UX.
- Optional `processing` status in API.
- Consider async Roboflow if timeouts observed.

---

## 9. Acceptance criteria

### Upload (N=2)

- **AC-U1:** User uploads floor 0 and floor 1 in any order; neither triggers Roboflow until both saved.
- **AC-U2:** Batch CTA runs Roboflow twice; both floors `ready_for_review`.
- **AC-U3:** Plan validation shows correct per-floor preview/matrix.

### Catalog (N=2)

- **AC-C1:** Stacked room counts; one Search sends 2 profiles.
- **AC-C2:** No exact match returns similar plans with banner; user can select one.
- **AC-C3:** Select creates 2 uploads; batch Roboflow; 2 labeled previews in results.

### Draw (N=2)

- **AC-D1:** User draws floor 0 completely in setup before floor 1 tab shows complete.
- **AC-D2:** Cannot batch/continue with empty canvas on any floor.
- **AC-D3:** After batch, validation opens in edit mode, not blank draw wizard.

### General

- **AC-G1:** Single-floor behavior unchanged (auto-advance OK).
- **AC-G2:** Floor tabs never show `pending_source` / `source_configured` strings to users.
- **AC-G3:** Global method only — no UI to pick different methods per floor.

---

## 10. Test plan

| Layer | Tests |
|-------|-------|
| API | `test_generated_floorplans.py` similar fallback; `test_floor_reprocessing.py` batch; new drawn empty-grid rejection |
| Unit | `FloorSetupStep.test.tsx` — checklist, CTA gates, similar banner, draw save gate |
| E2E | `multifloor-template.spec.ts` — upload batch; add `multifloor-draw.spec.ts` |
| Manual | 3-floor catalog similar; 2-floor draw tab switching + autosave |

---

## 11. Non-goals (this slice)

- Per-floor mixed sources (floor 0 upload + floor 1 draw).
- Per-floor independent catalog searches.
- Immediate Roboflow after each upload when N>1.
- Async/background batch jobs (unless Phase 4 needed).
- Migrating legacy single-floor projects.

---

## 12. Reference — as-built code pointers

```
FloorSetupStep.tsx       Phase A/B/C shell, batch CTA
GeneratedFloorplanForm   Catalog UI + similar results
floor_batch_service.py   Roboflow batch (upload/generated)
drawn_floorplan_service  Canvas prep + grid save
PlanJourney ReviewStep   Draw + validation (to slim for multifloor draw)
catalogFloorProfiles.ts  Per-floor count defaults + normalization
cubicasa_dataset_poc.py  Floor-scoped match keys for upper floors
```

---

## 13. Handoff checklist for implementation-engineer

Before coding:

- [ ] Read this doc + `UX_FLOORPLAN_SOURCE_FLOW_REDESIGN.md`
- [ ] Confirm draw minimum content rule with product (§6 FR-MF-07)
- [ ] Identify extractable draw component from `ReviewStep` (~lines 788–1400 in `PlanJourney.tsx`)

Implementation order: **Phase 1 → Phase 2 → Phase 3 → Phase 4**

After each phase: run `FloorSetupStep.test.tsx`, relevant API tests, and manual 2-floor smoke.

---

*Document generated from stakeholder answers (2026-07-01) and technical analysis of the as-built multi-floor flow.*
