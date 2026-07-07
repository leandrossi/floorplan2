# Technical Analysis: Corrección de Búsqueda de Ejemplos de Planos

Date: 2026-06-29

Status: ready for implementation

Source: `docs/BA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md`

Supersedes (search contract only): `docs/TA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` § Template matching

---

## Current Behavior

### Search pipeline (confirmed)

```
FloorSetupStep.searchTemplates()
  → GET /api/projects/{id}/template-floorplans?dormitorios=…&banos=…
  → template_floorplans.search_template_floorplans()
  → FloorplanTemplateImportService.search()
  → rank_templates(active_templates, counts, limit=10)
  → TemplateSearchResponse { candidates[] }
```

`rank_templates` scores **every** active template, sorts by `(weighted_distance ASC, -exact_match_count DESC, template_id ASC)`, and returns the top 10 — **including non-exact matches**.

```57:74:apps/api/app/services/floorplan_template_matcher.py
def rank_templates(
    templates: list[FloorplanTemplate],
    requested_counts: dict[str, Any],
    *,
    limit: int = 10,
) -> list[tuple[FloorplanTemplate, int, int, str, str]]:
    ...
    scored.sort(key=lambda row: (row[1], -row[2], row[0].template_id))
    return scored[:limit]
```

For input `1/1/1/1/0/0/0` the catalog has **two** templates with `weighted_distance == 0`:

| template_id | label | dormitorios |
|-------------|-------|-------------|
| `res-1bed-1bath-001` | 1 dormitorio… | 1 |
| `res-1bed-1bath-studio-001` | Monoambiente | 1 |

The matcher returns **10** candidates: those 2 exact + 8 partials with `match_explanation` like `"Difiere en dormitorios 2 vs 1 pedidos"`.

### UI (confirmed)

`TemplateFloorplanSelector` already:

- Renders preview `<img>` with `alt={candidate.label}` when `preview_url` is set.
- Hides `match_explanation` and title from visible content.
- Shows empty state with `role="status"` when `searched && candidates.length === 0`.

**Missing:** non-blocking note when `0 < N < 10` (RF-4).

### Preview endpoint (confirmed)

`GET /api/catalog/floorplan-templates/{template_id}/preview` is public (no project auth), reads PNG from `apps/api/app/catalog/floorplan_templates/previews/`, returns `image/png`. Tests pass in `test_template_preview_endpoint_serves_png`.

### Catalog (confirmed)

- 12 active templates in `catalog.json`.
- All 12 have `preview_image` and PNG files.
- `res-1bed-1bath-studio-001` duplicates `environment_counts` of `res-1bed-1bath-001` (both use `seed: 0` in `build_seed_templates.py` → identical geometry).

---

## Relevant Files And Flows

| Layer | File | Role |
|-------|------|------|
| Matcher | `apps/api/app/services/floorplan_template_matcher.py` | Distance, quality, explanation, ranking |
| Import/search | `apps/api/app/services/floorplan_template_import_service.py` | DB load + `search()` delegates to matcher |
| API | `apps/api/app/routers/template_floorplans.py` | Query params → counts → response mapping |
| Schema | `apps/api/app/schemas/floors.py` | `TemplateCandidateResponse`, `TemplateSearchResponse` |
| Preview | `apps/api/app/routers/catalog_templates.py` | Static PNG serve |
| Catalog seed | `apps/api/app/catalog/floorplan_templates/catalog.json` | Metadata index |
| Catalog generator | `apps/api/app/catalog/floorplan_templates/build_seed_templates.py` | Procedural layouts + PNG generation |
| Template payloads | `apps/api/app/catalog/floorplan_templates/templates/*.json` | Struct/rooms per template |
| Model | `apps/api/app/db/models/floorplan_template.py` | `ENVIRONMENT_COUNT_KEYS` (7 fields) |
| Web selector | `apps/web/src/components/journey/FloorSetupComponents.tsx` | Count inputs, results grid |
| Web step | `apps/web/src/components/journey/FloorSetupStep.tsx` | Search state, API call |
| API client | `apps/web/src/lib/api.ts` | `searchTemplateFloorplans` |
| Types | `apps/web/src/lib/types.ts` | `TemplateCandidate` |
| API tests | `apps/api/tests/test_template_floorplans.py` | Contract tests (several assume fill-to-10) |
| Web tests | `apps/web/src/components/journey/FloorSetupStep.test.tsx` | Search + empty state |
| E2E | `apps/web/e2e/multifloor-template.spec.ts` | Multifloor batch (mocked search; no exact-only assertion) |
| QA doc | `docs/QA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` | T-03, T-04, T-U* assume old contract |

**Unchanged by this slice:** `POST /projects/{id}/floors/{floor_id}/template-floorplan` → `TemplateFloorplanService` → review pipeline.

---

## Constraints

1. **Product:** exact match on all 7 `ENVIRONMENT_COUNT_KEYS`; `0` means environment must be absent.
2. **Determinism:** same counts + same catalog → same ordered results; tie-break `template_id` ASC.
3. **No fuzzy fallback** in main flow (out of scope).
4. **Catalog size:** 12 templates today; many count combinations will return 0–2 results until content grows (R-1).
5. **Backward compatibility:** web/mobile clients may still read `match_quality` / `match_explanation`; breaking removal is optional.
6. **Performance:** O(n) scan over active templates is fine for n < 100; no index/DB query change needed.
7. **Monoambiente:** product rejects semantic false exact for “1 dormitorio” searches — requires catalog metadata fix, not matcher logic alone.

---

## Decisions On BA Open Questions

### Q1 — Matcher: filter in `rank_templates` vs new method?

**Decision:** Add `filter_exact_templates()`; leave `rank_templates()` unchanged.

| Approach | Pros | Cons |
|----------|------|------|
| Change `rank_templates` to filter | One function | Breaks future “similar templates” endpoint; breaks existing tests that assert fill-to-10 |
| **New `filter_exact_templates`** | Clear contract; `rank_templates` reusable for future slice | Small duplication of scoring loop |
| Filter in router | Fast | Business logic in HTTP layer |

Implementation sketch:

```python
def filter_exact_templates(
    templates: list[FloorplanTemplate],
    requested_counts: dict[str, Any],
    *,
    limit: int = 10,
) -> list[tuple[FloorplanTemplate, int, int, str, str]]:
    requested = _normalize_counts(requested_counts)
    exact_rows = []
    for template in templates:
        candidate = _normalize_counts(template.environment_counts_json)
        distance = weighted_distance(requested, candidate)
        if distance != 0:
            continue
        exact = exact_match_count(requested, candidate)
        quality = "exact"
        explanation = match_explanation(requested, candidate)
        exact_rows.append((template, distance, exact, quality, explanation))
    exact_rows.sort(key=lambda row: row[0].template_id)
    return exact_rows[:limit]
```

`FloorplanTemplateImportService.search()` switches from `rank_templates` → `filter_exact_templates`.

### Q2 — API response: keep `match_explanation`?

**Decision:** Keep fields `match_quality`, `match_explanation`, `rank` in the response (no breaking change). For exact-only results they become redundant but stable:

- `match_quality` → always `"exact"`
- `match_explanation` → always `"Coincidencia exacta con los ambientes solicitados."`
- `rank` → 1..N

**Optional enhancement (low cost):** add `catalog_limited: bool` to `TemplateSearchResponse` (`true` when `0 < len(candidates) < 10`) so the UI does not infer policy. Not required — UI can use `candidates.length`.

Do **not** add `weighted_distance` to the public API (internal only).

### Q3 — Catalog expansion strategy?

**Decision:** Offline duplication via `build_seed_templates.py` — new template IDs with distinct layout seeds/geometries. No runtime procedural generation.

Rationale:

- Pipeline already exists (`write_seed_files` → JSON + PNG).
- Product wants visually distinct options for the same count profile.
- Duplicating geometry under a new ID is acceptable for MVP; distinct `seed` / layout boxes is better.

**Minimum catalog work for acceptance:**

1. Fix `Monoambiente` metadata (see Q4).
2. Add **2** new `1/1/1/1/0/0/0` variants (`res-1bed-1bath-002`, `res-1bed-1bath-003`) with new 1-bedroom layout patterns in `build_layout()`.
3. Regenerate `catalog.json`, `templates/*.json`, `previews/*.png` via `write_seed_files`.

Target after fix: **3** exact results for `1/1/1/1/0/0/0` (001 + 002 + 003). Adjust AC #2 in implementation PR if product accepts 3 instead of 2.

### Q4 — Monoambiente: `dormitorios: 0` vs `layout_type`?

**Decision:** Reclassify studio to `dormitorios: 0`. **Do not** add `layout_type` in this slice.

| Option | Effort | Outcome |
|--------|--------|---------|
| **`dormitorios: 0`** | S — catalog + seed regen only | Excluded from `1 dormitorio` search; matches `0/1/1/1/0/0/0` |
| `layout_type` field | M — schema, import, matcher, migration | Flexible but overkill for one template |
| Remove template | S | Loses studio entirely |

Follow-up: add a dedicated monoambiente search path only if product later asks for explicit studio UX (e.g. helper copy “¿Monoambiente?” sets dormitorios=0).

Also add a **single-room layout** in `build_layout()` for studio (today studio uses the same 1-bed seed-0 layout as `res-1bed-1bath-001`).

### Q5 — Preview auth?

**Decision:** Public `/api/catalog/floorplan-templates/{id}/preview` is **sufficient for MVP/production**.

- Assets are generic catalog content, not project PII.
- Search endpoint already requires project context; preview URLs are guessable but low sensitivity.
- **Hardening (non-blocking):** add `Cache-Control: public, max-age=86400` on `FileResponse`; consider CDN in deploy.

No project token on preview in this slice.

### Q6 — Docs/tests to update?

| File | Change |
|------|--------|
| `apps/api/app/services/floorplan_template_matcher.py` | Add `filter_exact_templates` |
| `apps/api/app/services/floorplan_template_import_service.py` | Use filter in `search()` |
| `apps/api/tests/test_template_floorplans.py` | Rewrite T-04; add exact-only cases |
| `apps/api/tests/test_floorplan_template_matcher.py` | **New** — unit tests for filter, distance, monoambiente exclusion |
| `apps/api/app/catalog/floorplan_templates/build_seed_templates.py` | Studio counts + new 1-bed layouts |
| `apps/api/app/catalog/floorplan_templates/catalog.json` | Regenerated |
| `apps/api/app/catalog/floorplan_templates/templates/*.json` | Regenerated |
| `apps/api/app/catalog/floorplan_templates/previews/*.png` | Regenerated |
| `apps/web/src/components/journey/FloorSetupComponents.tsx` | RF-4 limited-catalog message |
| `apps/web/src/components/journey/FloorSetupStep.test.tsx` | Test limited-catalog note |
| `apps/web/e2e/multifloor-template.spec.ts` | Optional: assert no partial copy (mock-only e2e has limited value) |
| `docs/BA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` | Revoke fill-to-10 language |
| `docs/UX_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` | Same |
| `docs/QA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` | Replace T-04, add exact-only cases |

---

## Recommended Approach

Single vertical slice, backend-first:

### Phase 1 — Matcher + API (S, ~0.5 day)

1. Implement `filter_exact_templates`.
2. Wire `import_service.search()` to use it.
3. Rewrite API tests:
   - `test_search_returns_only_exact_matches` for `1/1/1/1/0/0/0` → all `match_quality == "exact"`, len ≤ 10.
   - `test_search_no_fill_when_fewer_than_ten_exacts` → e.g. `4/2/1/1/0/0/0` returns 1, not 10.
   - Remove/replace `test_search_returns_up_to_ten_candidates`.
   - Keep `test_exact_match_ranks_first` or merge into exact-only test.
4. Add `test_floorplan_template_matcher.py` for unit coverage (weighted distance, filter edge cases).

### Phase 2 — Catalog content (M, ~0.5–1 day)

1. Studio: `dormitorios: 0`, new single-room layout, regen preview.
2. Add 2× `1/1/1/1` layout variants (new layout boxes in `build_layout`).
3. Run `write_seed_files` or `scripts/seed_api_catalog.py` in dev; verify 12 + N templates import.

### Phase 3 — UI message (XS, ~1–2 h)

In `TemplateFloorplanSelector`, after results grid opening, when `searched && !loading && candidates.length > 0 && candidates.length < 10`:

```tsx
<p className={styles.muted} role="status">
  Encontramos {candidates.length} ejemplos con esos ambientes. Por ahora no hay más opciones en el catálogo.
</p>
```

Place **above** the grid (status before content) for screen-reader order. Selection remains enabled.

### Phase 4 — Docs (S, ~1 h)

Update BA/UX/QA docs per table above.

**Total estimate:** 1.5–2.5 dev days including catalog art pass and test updates.

---

## Options Considered (Summary)

| Area | Recommended | Alternative rejected |
|------|-------------|----------------------|
| Match | Exact filter | Keep ranking + client-side filter (leaks partials to API consumers) |
| Matcher API | New `filter_exact_templates` | Mutate `rank_templates` |
| Studio | `dormitorios: 0` | `layout_type` taxonomy |
| Catalog growth | Seed script + new layouts | Runtime generation |
| API fields | Keep existing + optional `catalog_limited` | Strip `match_explanation` (breaks clients/tests) |
| Preview | Public + cache headers | Require project session |

---

## Risks

| ID | Risk | Mitigation |
|----|------|------------|
| R-1 | Many searches return 0–1 results | RF-4 message; track `template_search_zero_results`; catalog backlog |
| R-2 | Studio `dormitorios: 0` changes studio discoverability | Document that studio = 0 dormitorios; future UX hint |
| R-3 | Tests assume 10 results | Rewrite in Phase 1 before merge |
| R-4 | New layouts invalid for struct encoding | Run existing import validation + `selectTemplate` integration test |
| R-5 | `build_seed_templates` PNG gen fails silently (empty bytes fallback) | Verify preview files non-empty after regen |
| R-6 | AC #2 says “2 results” until monoambiente fix | Update AC to 3 after catalog expansion, or keep 1 until variants land |

---

## Validation Plan

### Automated

| ID | Test | Expected |
|----|------|----------|
| API-EX-01 | `GET template-floorplans` with `1/1/1/1/0/0/0` | `len(candidates) >= 1`, all `match_quality == "exact"`, no partial explanations |
| API-EX-02 | Same query | `res-1bed-1bath-studio-001` **not** in results (post studio fix) |
| API-EX-03 | Query with no exact match (e.g. `5/5/5/5/0/0/0`) | `candidates == []` |
| API-EX-04 | Query `2/1/1/1/0/0/0` | Returns only exact 2-bed templates, count < 10, no fill |
| API-EX-05 | Determinism | Two identical calls → same `template_id` order |
| API-EX-06 | Preview | Each returned candidate with `preview_url` returns 200 PNG |
| UNIT-01 | `filter_exact_templates` | Excludes `weighted_distance > 0` |
| UNIT-02 | `weighted_distance` | Bedroom mismatch > lavadero mismatch |
| UI-01 | `FloorSetupStep.test.tsx` | Limited-catalog `role="status"` when 1 < N < 10 |
| UI-02 | `FloorSetupStep.test.tsx` | Empty state unchanged for N=0 |
| UI-03 | `FloorSetupStep.test.tsx` | No visible “Difiere en” text |
| INT-01 | `test_template_select_creates_template_pipeline_run` | Still passes after search change |

### Manual QA

1. Self-serve journey → Elegir ejemplo → enter `1/1/1/1/0/0/0` → Buscar.
2. Confirm only image cards + CTA; no diff text.
3. Confirm limited-catalog note if N < 10.
4. Select example → floor reaches `ready_for_review`; preview renders in review.
5. Enter impossible counts → empty state, no cards.
6. Repeat on Planta 1 tab (counts per active floor unchanged).

### Regression

- Multifloor batch flow (`multifloor-template.spec.ts`).
- Auto-seed on empty catalog (`test_template_search_auto_seeds_empty_catalog`).

---

## Concrete Test Cases (QA Handoff)

```
Given catalog seeded with fixed 2026-06-29 content
When  GET /template-floorplans?dormitorios=1&banos=1&cocina=1&living_comedor=1&lavadero=0&cochera=0&oficina_escritorio=0
Then  response.candidates.length in {1, 3}  # 1 before catalog expansion, 3 after
And   forall c in candidates: c.match_quality == "exact"
And   "res-1bed-1bath-studio-001" not in candidate ids
And   no candidate.match_explanation contains "Difiere"

When  GET with dormitorios=0&banos=1&cocina=1&living_comedor=1&lavadero=0&cochera=0&oficina_escritorio=0
Then  "res-1bed-1bath-studio-001" in candidate ids

When  GET with dormitorios=9&banos=9&cocina=9&living_comedor=9
Then  candidates == []

When  UI search returns 2 candidates
Then  visible status text matches /Encontramos 2 ejemplos/
And   2 "Usar este ejemplo" buttons enabled
```

---

## Open Questions

None blocking implementation. Assumptions recorded:

| ID | Assumption | Owner if wrong |
|----|------------|----------------|
| A-1 | Studio discoverability via `dormitorios=0` is acceptable for MVP | Product |
| A-2 | Adding 2 layout variants for `1/1/1/1` is enough for this slice | Product/Design |
| A-3 | `catalog_limited` API field is optional; UI derives from `candidates.length` | Frontend |
| A-4 | Public preview URLs remain acceptable at launch | Security/DevOps |

---

## Handoff To Implementation

Priority order: **matcher + tests → catalog studio fix → UI message → catalog variants → docs**.

No DB migration required. Catalog changes re-import via existing seed endpoint or auto-seed on first search.

After implementation, update `docs/BA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md` status to `implemented` and link this TA doc.
