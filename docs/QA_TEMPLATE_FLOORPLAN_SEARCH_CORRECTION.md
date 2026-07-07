# QA Test Plan: Corrección de Búsqueda de Ejemplos de Planos

Date: 2026-06-29

Status: ready for implementation

Source:

- `docs/BA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md`
- `docs/TA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md`
- `docs/UX_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md`

Supersedes (search contract only):

- `docs/QA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` § Template catalog — casos **T-03**, **T-04**, **T-U2** (tie-breaker con relleno), y cualquier expectativa de “hasta 10 con cercanos”.

---

## Purpose

Definir estrategia de prueba, matriz de cobertura y casos concretos para el cambio de búsqueda de templates: **filtro exacto en 7 ambientes**, **sin relleno por similitud**, **mensaje de catálogo limitado**, **corrección Monoambiente**, y **presentación visual por preview**.

Usar este documento para implementar tests automatizados faltantes y ejecutar validación manual antes de merge.

---

## Behavior Contract

| Área | Contrato |
|------|----------|
| Match | Los 7 campos MVP deben coincidir exactamente: `dormitorios`, `banos`, `cocina`, `living_comedor`, `lavadero`, `cochera`, `oficina_escritorio`. |
| Significado de `0` | El plano **no debe tener** ese ambiente. No es comodín. |
| Resultados | Solo templates con `weighted_distance == 0`. Cero parciales en respuesta ni UI. |
| Cantidad | `len(candidates) == N` exactos disponibles, con `0 ≤ N ≤ 10`. **Prohibido** rellenar hasta 10. |
| Orden | Determinístico: `template_id` ascendente (post-filtro). |
| API payload | Mantener `match_quality`, `match_explanation`, `rank`, `preview_url`. En exact-only: `match_quality == "exact"`, `match_explanation` sin `"Difiere"`. |
| Catálogo limitado | UI: mensaje no bloqueante cuando `0 < N < 10`, **encima** de la grilla, `role="status"`. |
| Empty state | `N == 0` → `candidates: []` + mensaje guía con `role="status"`. |
| Monoambiente | `res-1bed-1bath-studio-001` con `dormitorios: 0` tras fix; **excluido** de búsqueda `1/1/1/1/0/0/0`. |
| Preview | Cada candidato activo expone `preview_url`; `GET /api/catalog/floorplan-templates/{id}/preview` → 200 PNG. |
| Selección | `POST .../template-floorplan` sin cambios; piso → `ready_for_review`. |
| Fuera de scope | Ranking fuzzy, CTA “ver parecidos”, `layout_type`, paginación. |

---

## Assumptions (no bloqueantes)

| ID | Supuesto | Si falla |
|----|----------|----------|
| A-1 | Catálogo post-merge incluye studio con `dormitorios: 0` y ≥3 variantes `1/1/1/1/0/0/0` (`001`, `002`, `003`) | Ajustar expectativas de conteo en API-EX-01 / UI-04 |
| A-2 | UI deriva catálogo limitado de `candidates.length`; no se requiere campo `catalog_limited` en API | Agregar caso API si se implementa el campo |
| A-3 | `rank_templates` sigue existiendo para uso futuro; solo `search()` usa `filter_exact_templates` | UNIT-05 verifica que rank sigue devolviendo parciales |
| A-4 | Preview público bajo `/api/catalog/...` es aceptable en MVP | Caso de seguridad manual opcional |

---

## Test Levels

```mermaid
flowchart TD
  U[Unit: filter_exact_templates, weighted_distance] --> A[API: search endpoint, preview, select]
  A --> W[Web unit: TemplateFloorplanSelector, FloorSetupStep]
  W --> E[E2E smoke: multifloor batch sin regresión]
  E --> M[Manual: journey, a11y, visual ops]
```

Prioridad: invariantes de matcher/API primero, luego UI de estados, regresión de selección/multifloor, manual visual al final.

---

## CI Commands

```bash
# Matcher + template API (slice principal)
python -m pytest apps/api/tests/test_floorplan_template_matcher.py \
  apps/api/tests/test_template_floorplans.py -q

# Frontend unit del selector
cd apps/web && npm test -- FloorSetupStep.test.tsx FloorSetupComponents.test.tsx

# Regresión multifloor (search usa helpers que dependen de candidatos)
python -m pytest apps/api/tests/test_multifloor_review_risk_proposals.py \
  apps/api/tests/test_floor_reprocessing.py -q

# E2E (mocked; validar que no rompe batch)
cd apps/web && npx playwright test e2e/multifloor-template.spec.ts
```

---

## Coverage Matrix

### Backend

| Archivo | Hoy | Post-implementación |
|---------|-----|---------------------|
| `floorplan_template_matcher.py` | Solo `rank_templates` | + `filter_exact_templates` |
| `floorplan_template_import_service.py` | `search()` → rank | `search()` → filter exact |
| `test_template_floorplans.py` | `test_search_returns_up_to_ten_candidates` (revocar) | API-EX-01..06 |
| `test_floorplan_template_matcher.py` | No existe | UNIT-01..05 |
| `catalog.json` + seed | Studio `dormitorios: 1` | Studio `dormitorios: 0`; +002, +003 |

### Frontend

| Archivo | Hoy | Post-implementación |
|---------|-----|---------------------|
| `FloorSetupComponents.tsx` | Sin mensaje N&lt;10; `<button>` crudo en card | RF-4 status; `Button` en CTA |
| `FloorSetupComponents.test.tsx` | Preview + empty | + limited catalog, no match text, DOM order |
| `FloorSetupStep.test.tsx` | Search + empty | + limited catalog vía integración |
| `Journey.module.css` | Radius 10–12px drift | Alinear ops (casos manuales VIS-*) |

### Revocados del plan anterior

| ID viejo | Motivo |
|----------|--------|
| T-04 Fill to 10 | Contrato revocado |
| T-03 Exact beats close (como ranking) | Reemplazado por exact-only |
| T-U2 Tie-breaker con distance > 0 | Solo aplica a `rank_templates`; no al search |

---

## Test Cases

Leyenda: **P0** release blocker · **P1** contrato UX/importante · **P2** seguimiento

---

### P0 — Matcher unit (`test_floorplan_template_matcher.py`)

| ID | Case | Given | When | Then | Automate |
|----|------|-------|------|------|----------|
| UNIT-01 | Filtro excluye parciales | Catálogo con exactos y no exactos para `2/1/1/1/0/0/0` | `filter_exact_templates(templates, counts)` | Todos los rows tienen distance `0`; ningún template con mismatch en bedroom | `test_filter_exact_templates_excludes_partials` |
| UNIT-02 | Peso de distancia | `requested` vs `candidate` difieren solo en `lavadero` vs solo en `dormitorios` | `weighted_distance()` | Mismatch dormitorios &gt; mismatch lavadero | `test_weighted_distance_bedroom_weighs_more` |
| UNIT-03 | Cero significa ausencia | Template con `cochera: 1`; request `cochera: 0` | `filter_exact_templates` | Template excluido | `test_zero_means_environment_absent` |
| UNIT-04 | Orden determinista | ≥2 exactos para mismo perfil | `filter_exact_templates` | `template_id` orden ascendente | `test_filter_exact_templates_sorts_by_template_id` |
| UNIT-05 | `rank_templates` intacto | Mismo fixture | `rank_templates(..., limit=10)` | Puede devolver parciales; primer exacto si existe | `test_rank_templates_still_returns_partials` |
| UNIT-06 | Límite máximo | Catálogo con &gt;10 exactos (fixture sintético) | `filter_exact_templates(..., limit=10)` | Máximo 10 resultados, todos exactos | `test_filter_exact_templates_respects_limit` |
| UNIT-07 | Studio excluido de 1-dorm | Studio `dormitorios: 0`; request `1/1/1/1/0/0/0` | `filter_exact_templates` | `res-1bed-1bath-studio-001` ∉ resultados | `test_studio_excluded_from_one_bedroom_search` |
| UNIT-08 | Studio incluido en 0-dorm | Studio `dormitorios: 0`; request `0/1/1/1/0/0/0` | `filter_exact_templates` | `res-1bed-1bath-studio-001` ∈ resultados | `test_studio_included_for_zero_bedroom_search` |

---

### P0 — API search (`test_template_floorplans.py`)

Query base (7 params explícitos salvo que se indique omisión):

`dormitorios`, `banos`, `cocina`, `living_comedor`, `lavadero`, `cochera`, `oficina_escritorio`

| ID | Case | Steps | Expected | Automate |
|----|------|-------|----------|----------|
| API-EX-01 | Solo exactos 1/1/1/1 | Seed catálogo → `GET .../template-floorplans?dormitorios=1&banos=1&cocina=1&living_comedor=1&lavadero=0&cochera=0&oficina_escritorio=0` | `len(candidates) ∈ {1, 3}` según fase catálogo; **∀c**: `match_quality == "exact"`; **∀c**: `"Difiere" not in match_explanation` | `test_search_returns_only_exact_matches` |
| API-EX-02 | Studio fuera de 1-dorm | Misma query que API-EX-01 | `res-1bed-1bath-studio-001` ∉ `template_id` | `test_search_excludes_studio_from_one_bedroom` |
| API-EX-03 | Studio en 0-dorm | `dormitorios=0&banos=1&cocina=1&living_comedor=1&lavadero=0&cochera=0&oficina_escritorio=0` | `res-1bed-1bath-studio-001` ∈ candidatos | `test_search_includes_studio_for_zero_bedroom` |
| API-EX-04 | Sin relleno | Perfil con 1 exacto conocido (ej. `4/2/1/1/0/0/0` o fixture documentado) | `len(candidates) == 1`; no 10 | `test_search_no_fill_when_fewer_than_ten_exacts` |
| API-EX-05 | Cero resultados | `dormitorios=9&banos=9&cocina=9&living_comedor=9&lavadero=0&cochera=0&oficina_escritorio=0` | `candidates == []` | `test_search_returns_empty_when_no_exact_match` |
| API-EX-06 | Determinismo HTTP | Dos `GET` idénticos API-EX-01 | Misma lista `template_id` en mismo orden | `test_search_is_deterministic_via_endpoint` |
| API-EX-07 | Params omitidos = 0 | Solo `dormitorios=2&banos=1&cocina=1&living_comedor=1` (sin lavadero/cochera/oficina) | Equivalente a `lavadero=0&cochera=0&oficina_escritorio=0`; solo exactos | `test_search_defaults_missing_counts_to_zero` |
| API-EX-08 | Preview por candidato | Tras API-EX-01 | **∀c** con `preview_url`: `GET preview_url` → 200, `content-type` PNG, body no vacío | `test_search_candidates_have_valid_previews` |
| API-EX-09 | Rank secuencial | `len(candidates) == N` | `rank` es `1..N` | `test_search_ranks_are_sequential` |

**Mantener sin cambio de contrato:**

| ID | Case | Expected |
|----|------|----------|
| API-REG-01 | `test_template_search_auto_seeds_empty_catalog` | Sigue pasando; primer search siembra catálogo |
| API-REG-02 | `test_template_select_creates_template_pipeline_run` | Selección post-search → `ready_for_review`, `pipeline_version=template` |
| API-REG-03 | `test_template_preview_endpoint_serves_png` | Preview estático 200 PNG |
| API-REG-04 | `test_invalid_template_fails_import` | Templates inválidos no entran al catálogo |

**Eliminar o reescribir:**

| Test actual | Acción |
|-------------|--------|
| `test_search_returns_up_to_ten_candidates` | **Eliminar** — contradice RF-3 |
| `test_exact_match_ranks_first` | **Fusionar** en API-EX-01 (ya no hay “primero” entre parciales) |

---

### P0 — Catálogo seed (post `build_seed_templates.py`)

| ID | Case | Steps | Expected | Automate |
|----|------|-------|----------|----------|
| CAT-01 | Studio metadata | Inspeccionar `catalog.json` | `res-1bed-1bath-studio-001.environment_counts.dormitorios == 0` | `test_catalog_studio_has_zero_bedrooms` o assert en import test |
| CAT-02 | Variantes 1-bed | Inspeccionar catálogo | Existen `res-1bed-1bath-002`, `res-1bed-1bath-003` con counts `1/1/1/1/0/0/0` | `test_catalog_has_three_one_bed_variants` |
| CAT-03 | Preview files | Por cada template activo | `preview_image` presente; PNG existe y `st_size > 0` | `test_catalog_previews_exist` |
| CAT-04 | Geometrías distintas | Comparar structs de 001/002/003 | No idénticos byte-a-byte (distribución comparable) | Manual o snapshot ligero en CAT job |
| CAT-05 | Import válido | `import_from_catalog_dir` | Todos los templates activos importan sin error | Existente + extensión |

---

### P0 — Frontend unit

#### `FloorSetupComponents.test.tsx` — `TemplateFloorplanSelector`

| ID | Case | Render props | Expected | Automate |
|----|------|--------------|----------|----------|
| UI-01 | Catálogo limitado | `searched=true`, `loading=false`, `candidates.length=2` | Texto `/Encontramos 2 ejemplos/`; `role="status"`; mensaje **antes** de `.templateResults` en DOM | `shows limited-catalog status when fewer than ten results` |
| UI-02 | Sin mensaje con 10 | `candidates.length=10` | No aparece texto “Por ahora no hay más opciones” | `hides limited-catalog status when ten results` |
| UI-03 | Sin mensaje pre-búsqueda | `searched=false`, `candidates=[...]` | Sin status de catálogo ni empty | `hides result messages before search` |
| UI-04 | Empty state | `searched=true`, `candidates=[]` | `role="status"` + “No encontramos ejemplos”; sin cards | Existente — mantener |
| UI-05 | Sin texto de match | Candidato con `match_explanation: "Difiere en dormitorios..."` | Texto no visible en documento | `does not render match_explanation` |
| UI-06 | Sin título visible | Candidato con `label` | `label` solo en `img[alt]`, no como heading/texto suelto | `uses label only as image alt` |
| UI-07 | Preview URL | `preview_url` set | `src` vía `assetUrl()` | Existente — mantener |
| UI-08 | Placeholder sin URL | `preview_url: null` | `.templatePreviewPlaceholder` visible; CTA habilitado | `renders placeholder when preview missing` |
| UI-09 | CTA habilitado con aviso | `candidates.length=2` + status | 2× “Usar este ejemplo” clickeables | `keeps selection enabled with limited catalog` |
| UI-10 | Loading | `loading=true` | Botón “Buscando...” disabled; sin status de resultados | `shows loading state on search button` |

#### `FloorSetupStep.test.tsx` — integración

| ID | Case | Steps | Expected | Automate |
|----|------|-------|----------|----------|
| UI-11 | Search llama API | Click “Buscar ejemplos” | `searchTemplateFloorplans` con 7 conteos del formulario | Existente — verificar params completos |
| UI-12 | Limited vía API mock | Mock 2 candidatos exactos | Status limitado visible tras search | `shows limited-catalog message after search` |
| UI-13 | Empty vía API mock | Mock `candidates: []` | Empty state | Existente |
| UI-14 | Selección intacta | Click “Usar este ejemplo” | `selectTemplateForFloor` llamado | Existente en auto-advance |
| UI-15 | Error búsqueda | Mock reject | `onError("No pudimos buscar ejemplos.")` | Nuevo si no cubierto |

---

### P1 — Accesibilidad y DOM (`FloorSetupComponents.test.tsx` + manual)

| ID | Case | Expected | Nivel |
|----|------|----------|-------|
| A11Y-01 | Orden de lectura | Con `0 < N < 10`: status limitado precede a imágenes en DOM | UI-01 (automated) |
| A11Y-02 | Empty status | Un solo `role="status"` para empty; no mezclado con error | UI-04 |
| A11Y-03 | Labels formulario | 7 inputs con `<label>` asociado | Manual o `getByLabelText` |
| A11Y-04 | Imágenes | Cada `img` tiene `alt` no vacío | UI-06 |
| A11Y-05 | Floor switcher | `tablist` / `tab` / `aria-selected` sin regresión | Existente SW-02 |

---

### P1 — Visual / CSS (manual)

| ID | Case | Steps | Expected |
|----|------|-------|----------|
| VIS-01 | Card radius ops | Inspeccionar `.templateCard` | `border-radius: 2px`; borde `--ops-rule`; fondo `#fffdf8` |
| VIS-02 | Floor switcher | Comparar con `.segmented` | `border-radius: 2px`; activo `--ops-blue-soft` |
| VIS-03 | Preview frame | Card con imagen | `aspect-ratio: 4/3`; `object-fit: contain`; borde inferior ops |
| VIS-04 | CTA componente | Card actions | `Button` (no `<button>` crudo) |
| VIS-05 | Grilla desktop | Viewport ≥820px | 2 columnas comparables |
| VIS-06 | Grilla mobile | Viewport &lt;640px | 1 columna; CTA full-width |

---

### P0 — Regresión multifloor y reprocessing

| ID | Case | Expected | Automate |
|----|------|----------|----------|
| REG-01 | `multifloor_helpers` search | Helper obtiene primer candidato **exacto** tras cambio | Tests que usan helper siguen verdes |
| REG-02 | `test_three_floor_template_flow_reaches_proposals` | Flujo 3 pisos completo | Sin cambio |
| REG-03 | `test_floor_reprocessing` template swap | Reprocess invalida downstream | Sin cambio |
| REG-04 | E2E `multifloor-template.spec.ts` | Batch 2 pisos con template | No regresión; opcional: mock sin `match_explanation` visible |

---

### P2 — No funcionales

| ID | Case | Expected | Nivel |
|----|------|----------|-------|
| NFR-01 | Latencia search | p95 &lt; 500 ms con 12–15 templates | Manual / benchmark ligero |
| NFR-02 | Preview cacheable | Response incluye cache headers (si implementado en TA Phase 5) | API header assert |
| NFR-03 | Sin fetch externo | Search/select no llama URLs externas | Manual / network off |

---

## Manual QA Checklist

Ejecutar con API + web locales (`NEXT_PUBLIC_API_BASE_URL` apuntando al API).

### Journey feliz — 1 dormitorio

1. Crear proyecto → 1 piso → origen **Elegir ejemplo**.
2. Ingresar `1 / 1 / 1 / 1 / 0 / 0 / 0` → **Buscar ejemplos**.
3. Verificar:
   - [ ] Solo cards con preview (sin “Difiere en…”).
   - [ ] Mensaje “Encontramos N ejemplos… Por ahora no hay más opciones…” con N &lt; 10.
   - [ ] Monoambiente **no** aparece.
   - [ ] N ≥ 1 (objetivo post-catálogo: N = 3).
4. **Usar este ejemplo** → piso `ready_for_review` → validación de plano muestra preview.

### Journey — monoambiente

1. Ingresar `0 / 1 / 1 / 1 / 0 / 0 / 0` → Buscar.
2. Verificar:
   - [ ] Aparece Monoambiente (`res-1bed-1bath-studio-001`).
   - [ ] No aparecen templates con `dormitorios ≥ 1` salvo que también tengan counts 0/1/1/1.

### Journey — sin stock

1. Ingresar combinación imposible (ej. `9 / 9 / 9 / 9 / 0 / 0 / 0`).
2. Verificar:
   - [ ] Empty state con guía de ajuste.
   - [ ] Cero cards.
   - [ ] `role="status"` anunciado (lector de pantalla o DevTools).

### Multifloor

1. Proyecto 2 pisos, template global.
2. Configurar Planta baja → buscar y seleccionar.
3. Cambiar tab Planta 1 → buscar otro perfil.
4. Verificar:
   - [ ] Conteos de búsqueda no persisten incorrectamente entre tabs (comportamiento sesión actual).
   - [ ] Batch disponible cuando ambos pisos configurados.

### Comparación visual ops

1. Comparar `FloorSetupStep` con paso de review del mismo journey.
2. Verificar tokens ops (VIS-01..06).

---

## Gherkin — casos críticos (handoff automatización)

```gherkin
Feature: Búsqueda exacta de templates

  Background:
    Given el catálogo está sembrado con contenido 2026-06-29

  Scenario: API devuelve solo exactos para 1/1/1/1
    When el cliente solicita template-floorplans con dormitorios=1 banos=1 cocina=1 living_comedor=1 lavadero=0 cochera=0 oficina_escritorio=0
    Then todos los candidatos tienen match_quality "exact"
    And ningún match_explanation contiene "Difiere"
    And res-1bed-1bath-studio-001 no está en los resultados

  Scenario: Monoambiente solo con 0 dormitorios
    When el cliente solicita template-floorplans con dormitorios=0 banos=1 cocina=1 living_comedor=1 lavadero=0 cochera=0 oficina_escritorio=0
    Then res-1bed-1bath-studio-001 está en los resultados

  Scenario: Sin relleno por similitud
    When el cliente solicita un perfil con un solo exacto en catálogo
    Then la cantidad de candidatos es 1
    And no se devuelven templates con ambientes distintos

  Scenario: UI avisa catálogo limitado
    Given la búsqueda devolvió 2 candidatos exactos
    Then se muestra un status "Encontramos 2 ejemplos con esos ambientes"
  And hay 2 botones "Usar este ejemplo" habilitados
    And no se muestra texto "Difiere"

  Scenario: UI empty state
    Given la búsqueda devolvió 0 candidatos
    Then se muestra "No encontramos ejemplos con esos ambientes"
    And no hay articles de template
```

---

## Implementation Checklist (tests a escribir)

| Prioridad | Archivo | Tests nuevos / cambios |
|-----------|---------|------------------------|
| 1 | `apps/api/tests/test_floorplan_template_matcher.py` | Crear archivo; UNIT-01..08 |
| 2 | `apps/api/tests/test_template_floorplans.py` | API-EX-01..09; eliminar fill-to-10 |
| 3 | `apps/web/src/components/journey/FloorSetupComponents.test.tsx` | UI-01..03, UI-05..06, UI-08..10 |
| 4 | `apps/web/src/components/journey/FloorSetupStep.test.tsx` | UI-12, UI-15 |
| 5 | Catálogo | CAT-01..03 en pytest o script de validación |
| 6 | `docs/QA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` | Marcar T-03/T-04 revocados; link a este doc |

---

## Exit Criteria

- [ ] Todos los casos **P0** automatizados en verde.
- [ ] `test_search_returns_up_to_ten_candidates` eliminado o reemplazado.
- [ ] Manual checklist ejecutado en self-serve al menos una vez.
- [ ] Cero texto “Difiere” visible en UI en prueba manual 1/1/1/1.
- [ ] Studio corregido verificado en API-EX-02 y API-EX-03.
- [ ] Regresión multifloor + select template sin fallos.

---

## Handoff

Listo para implementación en el mismo vertical slice que BA/TA/UX (matcher → catálogo → UI → tests).

Tras merge: actualizar `status: implemented` en este doc y en `BA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md`.
