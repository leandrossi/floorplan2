# TA: Floorplan source flow redesign — technical analysis

Date: 2026-06-30

Status: **ready for implementation**

Source: `docs/BA_FLOORPLAN_SOURCE_FLOW_REDESIGN.md`

---

## Current behavior

### Frontend routing (`PlanJourney.tsx`)

```
UploadStep
  if extendedSetup || project.floors.length > 0 → FloorSetupStep
  else → simple upload/draw (1 implicit floor, no PUT /floors)
```

- Simple path calls `api.uploadFloorplan` / `api.createDrawnFloorplan` (project-level, no `project_floors`).
- Extended path uses `api.setupFloors`, `api.setGlobalFloorSource`, per-floor upload/draw/catalog.

**Gap:** two code paths, incompatible data model for new projects entering via simple upload.

### Floor setup (`FloorSetupStep.tsx`)

Order today (extended only):

1. Floor count 1/2/3 → `PUT /api/projects/{id}/floors`
2. Global source segmented: `upload` | `drawn` | `generated`
3. `FloorReviewSwitcher` + per-floor config

Catalog uses `GeneratedFloorplanForm` with **one** 8-count profile per search, regardless of active floor tab.

### Backend CubiCasa

| Layer | Current | Gap |
|-------|---------|-----|
| `cubicasa_dataset_poc.py` | `parse_cubicasa_svg_text_counts` iterates all `Space` elements | No per-floor split; no `floor_count` on `CubiCasaPlan` |
| `cubicasa_floorplan_search.py` | Cached flat index | No filter by `floor_count` |
| `GeneratedFloorplanSearchRequest` | Single 8-field object | No `floor_profiles[]` |
| `GeneratedFloorplanService.search_candidates` | Ranks merged counts | Wrong for multi-floor projects |
| `select_candidate` | Reads `F1_scaled.png` only | Ignores F2/F3 |
| Preview router | `GET /api/cubicasa-floorplans/{sample_id}/preview` | Always F1 |

### Dataset (confirmed)

- 5000 samples; `floor_count` derivable from `Floor-N` groups in SVG.
- Multi-floor samples ship `F1_scaled.png` … `FN_scaled.png` (100% for N≤3 in sample set).

---

## Recommended approach

### Phase 1 — Unified floor setup UI

**Goal:** Single component; floor count always persisted before method selection.

1. Replace `UploadStep` body with evolved `FloorSetupStep` (or rename to `FloorplanSourceStep`).
2. `PlanJourney` `UploadStep` becomes thin wrapper: always render unified step.
3. On mount with `floors.length === 0`, show step **A** (floor count). No upload/draw UI until `PUT /floors` succeeds.
4. Remove `extendedSetup` state and "Multiple floors or examples" button.
5. For `floor_count === 1`, after successful upload/draw/catalog select, keep `maybe_auto_process_single_floor` behavior.

**Migration note:** Projects mid-flight with `active_upload` but no `project_floors` are legacy; out of scope per BA. New flow always creates floors first.

### Phase 2 — CubiCasa index extension

Extend `CubiCasaPlan` dataclass:

```python
@dataclass(frozen=True)
class CubiCasaPlan:
    sample_id: str
    floor_count: int
    counts_by_floor: tuple[dict[str, int], ...]  # index 0 = Floor-1
    # keep existing fields for POC compat
```

**Parser change** (`cubicasa_dataset_poc.py`):

- Walk `Floorplan Floor-N` groups (not global `root.iter()` for counts).
- For single-floor samples, `floor_count=1`, `counts_by_floor=(counts,)`.
- Single-floor search uses `counts_by_floor[0]` (equivalent to today if no multi-floor spaces leaked).

**Index cache:** invalidate on same mtime signature; rebuild stores enriched plans.

### Phase 3 — Search API contract

**Request** (breaking change for catalog search):

```python
class FloorEnvironmentCounts(BaseModel):
    dormitorios: int = Field(ge=0, le=10)
    banos: int = Field(ge=0, le=10)
    cocina: int = Field(default=1, ge=0, le=1)
    living_comedor: int = Field(default=1, ge=0, le=1)
    lavadero: int = Field(default=0, ge=0, le=1)
    cochera: int = Field(default=0, ge=0, le=1)
    oficina_escritorio: int = Field(default=0, ge=0, le=1)
    otros: int = Field(default=0, ge=0, le=3)

class GeneratedFloorplanSearchRequest(BaseModel):
    floor_profiles: list[FloorEnvironmentCounts] = Field(min_length=1, max_length=3)
```

- Backend validates `len(floor_profiles) == len(project.floors)`.
- Filter index: `plan.floor_count == len(floor_profiles)`.
- Match: for each `i`, `weighted_distance(requested[i], plan.counts_by_floor[i]) == 0`.
- Sort exact matches by `sample_id` ASC; take `[:limit]`.

**Backward compat:** `floor_profiles` length 1 with one profile = current single-floor behavior.

**Response candidate extension:**

```python
class GeneratedFloorplanCandidateResponse(BaseModel):
    ...
    sample_floor_count: int
    preview_urls: list[str]  # length = sample_floor_count
    environment_counts_by_floor: list[dict[str, int]]
```

### Phase 4 — Preview endpoint

```
GET /api/cubicasa-floorplans/{sample_id}/preview?floor=1
```

- Default `floor=1` if omitted (backward compat).
- Resolve `{data_root}/{sample_id}/F{n}_scaled.png` with path traversal checks.
- Return 404 if floor index out of range.

`preview_url_for_sample(sample_id, floor: int)` helper.

### Phase 5 — Multi-floor select

**Option A (recommended):** extend existing select endpoint

```
POST .../generated-floorplans/{candidate_id}/select
```

- Load candidate `storage_uri` (= `sample_id`).
- Load plan from index; verify `plan.floor_count == project.floor_count`.
- For each `floor_index`, read `F{floor_index+1}_scaled.png`, `UploadService.create_upload` for matching `ProjectFloor`.
- All-or-nothing in one DB transaction; rollback on any validation failure.
- Mark all floors `source_configured`; single-floor auto-process if N=1.

**Candidate model:** today one DB row per ranked result is fine; select applies to whole sample, not per-floor rows.

**Do not** create N candidate rows per search result (unnecessary complexity).

---

## Files to change

| Phase | File | Change |
|-------|------|--------|
| 1 | `PlanJourney.tsx` | Remove `extendedSetup`; always unified step |
| 1 | `FloorSetupStep.tsx` | 3-way segmented EN copy; wizard phases; absorb 1-floor upload UX |
| 1 | `Journey.module.css` | Optional: 3-column segmented at md+ |
| 2 | `cubicasa_dataset_poc.py` | Per-floor parser; `floor_count` on plan |
| 2 | `cubicasa_floorplan_search.py` | `search_plans(floor_profiles, ...)` |
| 3 | `generated_floorplans.py` (schemas) | `floor_profiles` |
| 3 | `generated_floorplan_service.py` | Multi-floor search + select |
| 4 | `cubicasa_floorplans.py` | `?floor=` query param |
| 3 | `GeneratedFloorplanForm.tsx` | Tabs for counts; single Search; grid previews |
| 3 | `api.ts`, `types.ts` | New request/response shapes |
| 5 | Tests | `test_generated_floorplans.py`, `test_cubicasa_floorplan_search.py`, `FloorSetupStep.test.tsx`, e2e |

---

## Options considered

| Option | Pros | Cons | Verdict |
|--------|------|------|---------|
| Keep `UploadStep` for N=1 | Less refactor | Two paths forever; floor count skipped | **Reject** |
| N candidate DB rows per sample | Per-floor select flexibility | UX is one sample for whole house | **Reject** |
| Separate search per floor | Simpler API | Wrong product semantics; mismatched samples | **Reject** (BA) |
| `?floor=` vs `/preview/{n}` | Query param backward compatible | — | **Accept** `?floor=` |

---

## Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| Breaking API for catalog search | Certain | Co-deploy web + API; only one client |
| 3-floor exact match returns 0 often | High | Coverage messaging; metrics |
| Select partial upload | Medium | DB transaction |
| Index rebuild slower with per-floor parse | Low | Same O(n) SVG reads; measure p95 |
| EN/ES copy split | Low | Phase 3 copy pass |

---

## Validation plan

```bash
# Unit
cd apps/api && .venv/bin/pytest \
  tests/test_cubicasa_dataset_poc.py \
  tests/test_cubicasa_floorplan_search.py \
  tests/test_generated_floorplans.py -q

# Web
cd apps/web && npm test -- --run src/components/journey/FloorSetupStep.test.tsx

# Manual
# 1. New project → upload step → pick 2 floors → Floor plan catalog tab
# 2. Fill counts on both tabs → Search → grid card with 2 previews
# 3. Select → both floors source_configured
# 4. 1 floor upload regression → plan-validation
```

---

## Implementation order

1. Parser + index + search unit tests (backend, no UI).
2. Preview `?floor=` + response shape.
3. Multi-floor select + tests.
4. Unified UI Phase 1.
5. Catalog form Phase 2 UI wiring.
6. E2E update.

---

## Handoff

```text
implementation-engineer

Implement docs/BA_FLOORPLAN_SOURCE_FLOW_REDESIGN.md per docs/TA_FLOORPLAN_SOURCE_FLOW_REDESIGN.md.

Order: backend parser/search/select → preview ?floor= → unify FloorSetupStep → catalog form tabs + preview grid.
```
