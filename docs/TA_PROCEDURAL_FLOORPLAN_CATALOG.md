# Technical Analysis And Architecture: Catálogo Procedural Offline de Planos

Date: 2026-06-30

Status: ready for implementation planning

Source: `docs/BA_PROCEDURAL_FLOORPLAN_CATALOG.md`

Supersedes:

- `docs/TA_RESPLAN_CATALOG_IMPORT.md` — reemplaza la fuente principal ResPlan por generación procedural interna.
- Se alinea con `docs/TA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md` para exact match, pero cambia el tamaño esperado del resultado principal de 10 a 5.

## Current Behavior

El flujo actual ya tiene gran parte del contrato de runtime:

```text
FloorSetupStep.searchTemplates()
  -> GET /api/projects/{project_id}/template-floorplans?dormitorios=...&otros=...
  -> template_floorplans.search_template_floorplans()
  -> FloorplanTemplateImportService.search()
  -> filter_exact_templates(active_templates, counts, limit=10)
  -> TemplateSearchResponse { candidates[] }
```

Hechos confirmados en el repo:

- `ENVIRONMENT_COUNT_KEYS` ya contiene las 8 claves: `dormitorios`, `banos`, `cocina`, `living_comedor`, `lavadero`, `cochera`, `oficina_escritorio`, `otros`.
- `filter_exact_templates()` ya excluye parciales y normaliza claves faltantes a `0`.
- `TemplateFloorplanService.materialize_for_floor()` copia `struct`, `rooms`, `rooms_inferred` a matrices `.npy`, escribe `review_bundle.json` y copia `floor_like_preview.png`.
- `template_validation.review_blocking_errors()` ya valida contra `validate_grid_for_alarm()` con markers sugeridos.
- `generate_procedural_templates.py` ya puede generar layouts procedurales, validarlos y producir variantes distintas por fingerprint de `struct`.
- `FloorplanTemplateImportService.catalog_is_current()` reimporta si la DB quedó stale respecto al payload actual del catálogo.

Brecha actual contra el BA:

- Catálogo actual: 120 templates, 12 perfiles, 10 templates por perfil; objetivo nuevo: 3600 templates, 720 perfiles, 5 templates por perfil.
- El endpoint busca con `limit=10`; debe pasar a contrato de 5 para este flujo.
- `floorplan_templates` guarda `environment_counts_json`; no tiene columnas indexables por ambiente, ni `variant_index`, `generator_version`, `generation_seed`, `matrix_checksum`, `validation_status`.
- La búsqueda sigue cargando activos y filtra en Python; el BA pide que DB pueda filtrar por ambientes e `is_active` sin escanear JSON en memoria.
- El generador procedural actual no enumera las 720 combinaciones, no escribe `generation_report.json`, no expone metadata `room_id -> room_type`, no modela ventanas (`struct=2`) y no valida `ReviewPlanner.validate()` después de materializar.
- El import híbrido actual conserva ResPlan si existe y completa con procedural; para este slice la fuente principal debe ser `procedural`.

## Relevant Files And Flows

| Area | File | Role |
|------|------|------|
| API search | `apps/api/app/routers/template_floorplans.py` | Query params -> counts -> response candidates. |
| Import/search | `apps/api/app/services/floorplan_template_import_service.py` | Importa catálogo estático a DB y busca templates activos. |
| Matching | `apps/api/app/services/floorplan_template_matcher.py` | Exact match y ranking legacy. |
| DB model | `apps/api/app/db/models/floorplan_template.py` | Tabla `floorplan_templates`; hoy JSON para conteos y matrices. |
| Materialización | `apps/api/app/services/template_floorplan_service.py` | Template -> workspace -> `review_bundle.json`. |
| Validación topológica | `apps/api/app/catalog/floorplan_templates/template_validation.py` | Wrapper de `validate_grid_for_alarm()`. |
| Procedural generator | `apps/api/app/catalog/floorplan_templates/generate_procedural_templates.py` | Layouts procedural valid-by-construction. |
| Hybrid importer | `apps/api/app/catalog/floorplan_templates/import_resplan_templates.py` | CLI offline actual; debe bifurcarse o reemplazarse para catálogo procedural completo. |
| Static catalog | `apps/api/app/catalog/floorplan_templates/catalog.json` | Índice versionado que alimenta DB seed. |
| Preview endpoint | `apps/api/app/routers/catalog_templates.py` | Sirve PNG desde `previews/`. |
| Web UI | `apps/web/src/components/journey/FloorSetupStep.tsx`, `FloorSetupComponents.tsx` | Captura ambientes, renderiza candidates y previews. |

## Goals And Non-Goals

Goals:

- Generar offline 720 combinaciones soportadas x 5 variantes = 3600 templates activos.
- Hacer que búsqueda runtime sea una query indexable a DB, ordenada por `variant_index`.
- Mantener el contrato de matrices `40x40` y valores `struct` `{0,1,2,3,4}`.
- Validar cada template contra el contrato de Plan check antes de activarlo.
- Hacer la corrida determinística por `generator_version` + seeds.
- Producir previews con ambientes distinguibles y metadata auditable.

Non-goals:

- Generación en caliente por request de usuario.
- Mantener ResPlan como fuente principal.
- Realismo arquitectónico avanzado.
- Búsqueda fuzzy o relleno con perfiles cercanos.
- Migrar el planner a grid variable.

## Constraints

- `living_comedor` siempre debe ser `1`; no generar perfiles con `0`.
- `banos` va de `1` a `3`; no hay perfiles sin baño.
- `dormitorios` va de `0` a `4`.
- `cocina`, `lavadero`, `cochera`, `oficina_escritorio` son binarios.
- `otros` va de `0` a `2`.
- `grid_shape` queda fijo en `[40, 40]` por compatibilidad con materialización y tests existentes.
- `cell_size_m=0.05` sigue siendo simbólico para templates; no usar estos templates para métricas físicas finas.
- El runtime no debe depender de Shapely, ResPlan, matplotlib ni del generador.

## Proposed Design

### Catalog Architecture

Mantener el patrón actual de catálogo estático importable, pero cambiar la fuente a procedural completo:

```text
apps/api/app/catalog/floorplan_templates/
  catalog.json
  generation_report.json
  sources/
    procedural_catalog_manifest.json
  templates/
    proc-<profile_slug>-v001.json
    ...
  previews/
    proc-<profile_slug>-v001.png
    ...
  generate_procedural_catalog.py
  generate_procedural_templates.py
  template_validation.py
```

`generate_procedural_templates.py` puede quedarse como librería de layout. Crear un CLI separado `generate_procedural_catalog.py` para orquestar enumeración, validación, escritura de artefactos y reporte. Evitar seguir extendiendo `import_resplan_templates.py`; su nombre y defaults ya arrastran decisiones viejas.

### Enumeration Contract

El enumerador debe producir exactamente:

```python
5 dormitorios values: 0..4
3 banos values: 1..3
1 living_comedor value: 1
2 cocina values: 0..1
2 lavadero values: 0..1
2 cochera values: 0..1
2 oficina_escritorio values: 0..1
3 otros values: 0..2
```

Total: `5 * 3 * 1 * 2 * 2 * 2 * 2 * 3 = 720`.

Cada perfil genera `variant_index` `1..5`. El orden de búsqueda público debe ser `variant_index ASC`.

### Template Payload Contract

Agregar metadata explícita sin romper matrices existentes:

```json
{
  "template_id": "proc-d2-b1-k1-liv1-lav0-coch0-of0-o0-v001",
  "version": 1,
  "label": "2 dormitorios, 1 bano, cocina, living comedor",
  "environment_counts": {
    "dormitorios": 2,
    "banos": 1,
    "cocina": 1,
    "living_comedor": 1,
    "lavadero": 0,
    "cochera": 0,
    "oficina_escritorio": 0,
    "otros": 0
  },
  "variant_index": 1,
  "generator_version": "procedural-v1",
  "generation_seed": 12345,
  "matrix_checksum": "sha256:...",
  "validation_status": "valid",
  "cell_size_m": 0.05,
  "grid_shape": [40, 40],
  "struct": [],
  "rooms": [],
  "rooms_inferred": [],
  "rooms_metadata": {
    "1": {"room_type": "living_comedor", "label": "Living comedor"},
    "2": {"room_type": "cocina", "label": "Cocina"}
  },
  "preview_image": "proc-d2-b1-k1-liv1-lav0-coch0-of0-o0-v001.png",
  "preview_source": "procedural_render",
  "source_name": "procedural",
  "source_url": null,
  "license_notes": "Synthetic layout generated in-repo; topology validated for alarm planning."
}
```

`rooms_metadata` debe ser requerido para `source_name="procedural"` en el nuevo generador. El importador puede aceptarlo como opcional al principio para no romper payloads viejos, pero el catálogo nuevo debe traerlo siempre.

`matrix_checksum` debe calcularse sobre una representación canónica de `struct`, `rooms` y `rooms_inferred`, no solo sobre `struct`, para detectar duplicados visuales/topológicos:

```text
sha256(json.dumps(
  {"struct": struct, "rooms": rooms, "rooms_inferred": rooms_inferred},
  sort_keys=True,
  separators=(",", ":")
))
```

### DB Model And Query Contract

Agregar columnas derivadas al modelo `floorplan_templates` y mantener el JSON como payload completo:

```text
dormitorios              int not null default 0
banos                    int not null default 0
cocina                   int not null default 0
living_comedor           int not null default 1
lavadero                 int not null default 0
cochera                  int not null default 0
oficina_escritorio       int not null default 0
otros                    int not null default 0
variant_index            int not null default 1
generator_version        varchar(64)
generation_seed          int
matrix_checksum          varchar(80)
validation_status        varchar(32) not null default 'unknown'
rooms_metadata_json      jsonb nullable
```

Índices recomendados:

```text
ix_floorplan_templates_exact_active:
  (dormitorios, banos, cocina, living_comedor, lavadero, cochera,
   oficina_escritorio, otros, is_active, variant_index)

uq_floorplan_templates_generator_variant:
  (generator_version, dormitorios, banos, cocina, living_comedor, lavadero,
   cochera, oficina_escritorio, otros, variant_index)
```

La query principal deja de cargar todos los activos:

```python
query = (
    db.query(FloorplanTemplate)
    .filter(
        FloorplanTemplate.is_active.is_(True),
        FloorplanTemplate.validation_status == "valid",
        FloorplanTemplate.dormitorios == counts["dormitorios"],
        FloorplanTemplate.banos == counts["banos"],
        FloorplanTemplate.cocina == counts["cocina"],
        FloorplanTemplate.living_comedor == counts["living_comedor"],
        FloorplanTemplate.lavadero == counts["lavadero"],
        FloorplanTemplate.cochera == counts["cochera"],
        FloorplanTemplate.oficina_escritorio == counts["oficina_escritorio"],
        FloorplanTemplate.otros == counts["otros"],
    )
    .order_by(FloorplanTemplate.variant_index.asc(), FloorplanTemplate.template_id.asc())
    .limit(5)
)
```

`filter_exact_templates()` puede quedar para tests unitarios y futuros flujos in-memory, pero el endpoint principal debe usar DB.

### Generator Pipeline

Nuevo comando:

```bash
python apps/api/app/catalog/floorplan_templates/generate_procedural_catalog.py \
  --output-dir apps/api/app/catalog/floorplan_templates \
  --generator-version procedural-v1 \
  --variants-per-profile 5
```

Pipeline:

1. Enumerar las 720 combinaciones en orden estable.
2. Para cada perfil, derivar un `profile_slug` estable y seeds base determinísticos.
3. Generar candidatos hasta obtener 5 válidos y no duplicados por `matrix_checksum`.
4. Asignar `variant_index` `1..5`.
5. Escribir JSON de template, PNG preview y entrada en `catalog.json`.
6. Validar consistencia global: 720 perfiles, 3600 templates, 5 por perfil.
7. Escribir `generation_report.json`.
8. Salir con código distinto de cero si cualquier perfil queda con menos de 5 válidos.

El generador debe producir ventanas. Regla mínima:

- identificar paredes exteriores de rooms principales;
- pintar al menos una ventana (`struct=2`) en dormitorios, living/comedor, cocina y oficina cuando exista pared exterior disponible;
- si no hay pared exterior disponible para un room, registrar excepción no bloqueante en metadata/reporte.

### Validation Pipeline

Cada template candidato debe pasar validaciones en este orden:

1. Shape real `40x40` para `struct`, `rooms`, `rooms_inferred`.
2. Valores `struct` soportados `{0,1,2,3,4}`.
3. `environment_counts` con las 8 claves exactas y rangos soportados.
4. `rooms_metadata` cubre todos los `room_id > 0`.
5. Al menos una celda interior y una pared.
6. Al menos una puerta principal tocando exterior.
7. Puertas internas suficientes según grafo de rooms/circulación.
8. Ventanas en ambientes principales cuando haya pared exterior disponible.
9. `review_blocking_errors(struct) == []`.
10. Materialización temporal con `TemplateFloorplanService` o helper equivalente.
11. `ReviewPlanner.validate()` sobre el `review_bundle.json` materializado sin `blocking_errors`.

La validación offline debe agrupar rechazos por código. Si `validate_grid_for_alarm()` devuelve strings sin código normalizado, crear un normalizador local para el reporte sin cambiar el planner todavía.

### Preview And Room Identification

Cambiar el preview procedural para colorear por `room_type`, no por `room_id` arbitrario. La UI debe poder mostrar una leyenda usando `rooms_metadata` o metadata adicional del candidate.

Contrato recomendado de colores:

| Room type | Preview purpose |
|-----------|-----------------|
| `living_comedor` | ambiente social principal |
| `cocina` | cocina |
| `dormitorio` | dormitorios |
| `bano` | baños |
| `lavadero` | lavadero |
| `cochera` | cochera |
| `oficina_escritorio` | oficina/escritorio |
| `otros` | ambiente adicional |

No escribir texto dentro del PNG como dependencia funcional. Mejor: colores en preview + leyenda accesible fuera del dibujo.

### Search API Response

Mantener compatibilidad con `TemplateCandidateResponse`, pero agregar campos útiles si la UI va a mostrar leyenda:

```python
class TemplateCandidateResponse(BaseModel):
    template_id: str
    label: str
    environment_counts: dict[str, int]
    match_quality: str
    match_explanation: str
    rank: int
    preview_url: str | None = None
    variant_index: int | None = None
    rooms_metadata: dict[str, Any] | None = None
```

Para este flujo:

- `match_quality` siempre `"exact"`.
- `match_explanation` siempre `"Coincidencia exacta con los ambientes solicitados."`.
- `rank` coincide con `variant_index` si hay 5 válidos.
- `limit` debe ser 5, no 10.

## Alternatives Considered

### Option A — Reuse current hybrid importer and set target_count=5

Pros:

- Menos código nuevo.
- Ya mezcla ResPlan/procedural y escribe catálogo.

Cons:

- Nombre y comportamiento siguen centrados en ResPlan.
- No enumera 720 combinaciones.
- No genera reporte ni metadata nueva.
- Riesgo de dejar fuente ResPlan como principal por accidente.

No recomendado como arquitectura final. Puede servir como referencia de escritura de catálogo.

### Option B — New procedural catalog CLI, reuse layout library

Pros:

- Contrato claro: procedural-only, offline, completo.
- Más fácil de testear contra 720x5.
- No arrastra decisiones de ResPlan.
- Permite reporte y versionado propios.

Cons:

- Requiere nuevo CLI y tests de cobertura completa.

Recomendado.

### Option C — Generate missing profiles on-demand and persist

Pros:

- Menor costo inicial de generación.
- DB se llena progresivamente.

Cons:

- Contradice BA: no generación runtime.
- Aumenta latencia y variabilidad.
- Peor para QA y reproducibilidad.

No recomendado.

## Migration Plan

### Phase 1 — Contract and DB columns

- Agregar columnas derivadas y metadata a `FloorplanTemplate`.
- Crear migración Alembic.
- En `import_from_catalog_dir()`, poblar columnas desde `environment_counts`, `variant_index`, `generator_version`, `generation_seed`, `matrix_checksum`, `validation_status`, `rooms_metadata`.
- Mantener `environment_counts_json` como payload completo.
- Cambiar búsqueda a query DB exacta con `limit=5`.

Acceptance:

- Tests actuales de exact match siguen pasando ajustados a 5.
- Payloads legacy sin columnas nuevas importan con defaults seguros, pero no son el catálogo objetivo.

### Phase 2 — Procedural full generator

- Crear `generate_procedural_catalog.py`.
- Implementar enumerador 720.
- Reducir variants por perfil a 5.
- Agregar `variant_index`, checksum, metadata de rooms y reporte.
- Extender procedural layout para ventanas y diversidad controlada.

Acceptance:

- Comando genera 3600 templates.
- Repetir comando con misma versión/seeds no produce diff.
- `generation_report.json` muestra `profiles_expected=720`, `templates_valid=3600`.

### Phase 3 — Validation hardening

- Crear validador offline compuesto para matriz + room metadata + ventanas + `ReviewPlanner.validate()`.
- Fallar la corrida si un perfil tiene menos de 5 válidos.
- Agregar tests con una muestra representativa y un test de enumeración completa barato.

Acceptance:

- 0 templates activos con `blocking_errors`.
- 0 duplicados por `matrix_checksum` dentro de cada perfil.

### Phase 4 — Catalog replacement

- Regenerar `catalog.json`, `templates/`, `previews/`.
- Eliminar del índice los perfiles ResPlan/híbridos antiguos.
- Conservar código ResPlan solo como legacy o moverlo fuera del path principal.
- Importar DB y verificar que se desactivan activos no listados.

Acceptance:

- DB activa exactamente 3600 templates procedural.
- Para cualquier combinación soportada, search devuelve 5.

### Phase 5 — UI legend and QA

- Exponer `variant_index` y metadata si se decide renderizar leyenda en UI.
- Ajustar copy/tests que esperan 10 resultados.
- QA visual de muestra por dimensión, no manualmente 3600.

Acceptance:

- Cards muestran preview y ambientes identificables.
- Seleccionar cualquier muestra representativa abre Plan check sin errores bloqueantes.

## Rollback Plan

Rollback de runtime:

1. Restaurar `catalog.json`, `templates/` y `previews/` del commit anterior.
2. Ejecutar seed/import del catálogo.
3. `FloorplanTemplateImportService.import_from_catalog_dir()` desactiva templates que ya no están listados.

Rollback de DB migration:

- Si la migración ya corrió, las columnas nuevas pueden quedar sin uso; el flujo viejo sigue pudiendo leer `environment_counts_json`.
- No hacer downgrade destructivo en producción salvo que haya una razón operativa clara. Las columnas son aditivas.

Rollback de generación:

- Mantener `generator_version` en payload y DB para distinguir catálogos.
- Si `procedural-v1` sale malo, reactivar versión anterior mediante reimport del catálogo anterior, no mediante edición manual de filas.

## Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| El generador actual produce layouts demasiado parecidos. | 5 alternativas percibidas como duplicadas. | Forzar familias de layout por `variant_index`, checksum y review visual por muestra. |
| Las ventanas son difíciles en rooms interiores. | Falsos rechazos. | Requisito condicional: ventana cuando exista pared exterior disponible; registrar excepción. |
| 3600 JSON con matrices agranda repo/DB. | Seed más lento y repo pesado. | Medir tamaño; comprimir PNG; mantener matrices en DB por ahora para compatibilidad. |
| Validar `ReviewPlanner` para 3600 puede tardar. | CI/job lento. | Separar test rápido de enumeración y job completo manual/CI nightly si hace falta. |
| Columnas derivadas divergen del JSON. | Búsqueda incorrecta. | Importador es única fuente de escritura; tests comparan columnas vs `environment_counts_json`. |
| Cambio 10 -> 5 rompe tests/UI copy. | Fallos de regresión. | Ajustar API tests, web tests y e2e mockeados en el mismo slice. |

## Validation Plan

Automated:

- `apps/api/tests/test_procedural_floorplan_validation.py::test_supported_environment_profiles_match_ba_range`.
- `apps/api/tests/test_procedural_floorplan_validation.py::test_procedural_generator_produces_review_valid_variants_for_supported_range`.
- `apps/api/tests/test_procedural_floorplan_validation.py::test_static_catalog_templates_have_no_matrix_validation_blockers`.
- `test_generated_template_payload_has_required_metadata`.
- `test_generated_matrix_checksum_is_unique_within_profile`.
- `test_generated_templates_pass_review_blocking_errors`.
- `test_import_populates_exact_match_columns_from_payload`.
- `test_search_queries_db_columns_and_returns_five_ordered_variants`.
- `test_catalog_is_current_detects_stale_matrix_and_metadata`.
- `test_template_select_materializes_generated_template_without_review_errors`.
- `test_preview_endpoint_serves_generated_png`.

Focused commands:

```bash
python apps/api/app/catalog/floorplan_templates/generate_procedural_catalog.py \
  --output-dir apps/api/app/catalog/floorplan_templates \
  --generator-version procedural-v1 \
  --variants-per-profile 5

pytest apps/api/tests/test_procedural_floorplan_validation.py -q

pytest \
  apps/api/tests/test_resplan_template_import.py \
  apps/api/tests/test_floorplan_template_matcher.py \
  apps/api/tests/test_template_floorplans.py \
  -q

cd apps/web && npm run typecheck && npm run test
```

Post-development gate:

Run `pytest apps/api/tests/test_procedural_floorplan_validation.py -q` after the procedural generator, DB import/search changes, and catalog regeneration are complete. This is the release blocker for AC-1, AC-3 and AC-7: it must prove that every supported profile can produce 5 distinct variants and that both generated candidates and the checked-in static catalog pass matrix validation without `blocking_errors`.

Manual QA:

- Buscar perfiles representativos: studio, 0 cocina, 4 dormitorios, 3 baños, cochera, lavadero, oficina, `otros=2`.
- Confirmar 5 cards exactas para cada perfil.
- Confirmar que las 5 previews no son iguales.
- Seleccionar al menos una card por clase de perfil y abrir Plan check.
- Verificar que el preview permite identificar ambientes por color/leyenda.

## Open Questions

None blocking.

Assumptions:

- `5` variantes reemplaza el contrato anterior de `10` en el flujo principal.
- `source_name="procedural"` es la única fuente activa objetivo para este catálogo completo.
- Las columnas derivadas en DB son aceptables aunque dupliquen datos de `environment_counts_json`.
- La primera versión puede regenerar el catálogo completo; regeneración parcial queda fuera de este slice.

## Recommended Approach

Implementar Option B: un CLI procedural-only nuevo, con migración aditiva de DB y búsqueda exacta por columnas. Reusar `generate_procedural_templates.py`, `template_validation.py`, el patrón de catálogo estático y `TemplateFloorplanService.materialize_for_floor()`, pero reemplazar el contrato de contenido a 720 perfiles x 5 variantes y mover ResPlan a legacy.

Orden recomendado de trabajo: DB/query contract -> generator full -> validation/report -> catalog regen -> UI/test adjustments.
