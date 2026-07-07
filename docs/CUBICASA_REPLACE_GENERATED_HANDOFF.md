# Handoff: Reemplazar "Generar plano" por búsqueda CubiCasa5K (límite 10, solo exactos)

Date: 2026-06-30 (rev. 2)

Status: **ready for implementation**

Audience: nuevo agente con skill `implementation-engineer`

Related documents:

- `docs/BA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md` — patrón de búsqueda exacta en templates (referencia UX/contrato, **no** reutilizar pipeline template)
- `docs/UX_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` — wizard multi-piso y estados
- `docs/BA_PROCEDURAL_FLOORPLAN_CATALOG.md` — catálogo procedural (distinto de CubiCasa)

---

## Resumen ejecutivo

Reemplazar y **eliminar** el flujo de **Generar plano** (OpenAI image generation) por **búsqueda en CubiCasa5K local**. No se mantiene código ni configuración de generación por IA. Devolver hasta **10 candidatos con coincidencia exacta** (si hay menos de 10 exactos, mostrar solo los disponibles — **sin rellenar** con matches parciales). Al seleccionar uno, copiar `F1_scaled.png` al pipeline de **upload** existente (OCR / validación), **no** al pipeline de templates/matrices.

POC validado:

```bash
PYTHONPATH=apps/api python -m app.catalog.floorplan_templates.cubicasa_dataset_poc \
  --data-root .data/cubicasa5k/cubicasa5k \
  --dormitorios 2 --banos 1 --cocina 1 --living-comedor 1 \
  --limit 5 --exact-only
# → total_candidates_found: 138, variants_returned: 5
```

Dataset local confirmado:

```
/home/leandrossi/dev/floorplan2/.data/cubicasa5k/cubicasa5k/
  {colorful|high_quality}/<id>/model.svg
  {colorful|high_quality}/<id>/F1_scaled.png
```

Licencia CubiCasa5K: **CC BY-NC 4.0** — validar uso comercial antes de producción.

---

## Decisiones de producto (confirmadas)

| Tema | Decisión |
|------|----------|
| Límite de resultados | **10** (máximo; puede devolver menos) |
| Criterio de match | **Solo coincidencia exacta** en los 8 conteos (`weighted_distance == 0`) |
| Si hay <10 exactos | Mostrar **solo** los exactos disponibles + mensaje de catálogo limitado |
| Si hay 0 exactos | Empty state; **no** mostrar cercanos |
| Dataset | Local en `CUBICASA_DATA_ROOT` (default `.data/cubicasa5k/cubicasa5k`) |
| Post-select | Pipeline **upload** (`UploadService.create_upload`) |
| Source type interno | Renombrar `"generated"` → **`"catalog"`** (eliminar `"generated"`) |
| Campos de búsqueda | 8 conteos de ambientes (igual que templates) |
| Generación AI | **Eliminar** — no mantener OpenAI, prompts ni adapters de imagen |
| Endpoints | Renombrar `/generated-floorplans` → **`/catalog-floorplans`** |

## Decisiones pendientes (asumir defaults en v1)

| Tema | Default recomendado | Riesgo si se decide distinto |
|------|---------------------|------------------------------|
| Remote SVG cache (Megastep) | **No** en v1 | Solo dataset local extraído |
| CTA "ver parecidos" (fuzzy) | **Fuera de scope** | Iteración futura separada |

---

# 1. Product Business Analyst

## Problem statement

El origen `generated` dependía de generación por imagen (OpenAI) y ya no se usará. El usuario necesita elegir un plano real del catálogo según cantidad de ambientes y continuar al pipeline de revisión/detection.

## Users and jobs

- **Self-serve / ventas asistida:** configuran plantas, eligen plano, avanzan a Plan check.
- Job: "Dame opciones de planos que coincidan con mi programa (dormitorios, baños, etc.) y dejame elegir uno".

## In scope

- Reemplazar **Generar plano** por **Buscar planos** usando CubiCasa5K local.
- Renombrar source type `generated` → `catalog` en backend, frontend y DB.
- **Eliminar** código de generación AI (OpenAI adapter, prompt builder, config de imagen).
- Búsqueda por conteos: dormitorios, baños, cocina, living/comedor, lavadero, cochera, oficina, otros.
- Devolver hasta **10 candidatos exactos** con preview PNG (si hay 3 exactos, devolver 3).
- Al elegir: copiar `F1_scaled.png` → upload → validación existente.
- Multifloor: búsqueda/selección **por planta activa**.
- Metadata de respuesta: `total_candidates_found`, `limit`, `variants_returned`, `coverage_status`.

## Out of scope (v1)

- Cualquier generación AI / prompts / OpenAI image (código a **borrar**, no desactivar).
- Importar CubiCasa a matrices 40×40 (flujo `template`, no este).
- Filtros por m², cocina abierta/cerrada, descripción libre.
- Indexación remota (Megastep cache) en producción.
- CTA "ver parecidos" / búsqueda fuzzy como flujo principal.

## Functional requirements

| ID | Requisito |
|----|-----------|
| FR-1 | Con origen `catalog`, el CTA es "Buscar planos" (no "Generar plano"). |
| FR-2 | El usuario ingresa 8 conteos de ambientes. |
| FR-3 | La API devuelve **solo** candidatos con match exacto, hasta 10. |
| FR-4 | Cada candidato muestra preview PNG del dataset. |
| FR-5 | "Usar este plano" crea un upload válido y marca la planta como configurada. |
| FR-6 | Respuesta incluye `total_candidates_found`, `limit`, `variants_returned`, `coverage_status`. |
| FR-7 | Si hay 0 exactos, mensaje claro + sugerencia de ajustar conteos o usar upload/dibujar. |
| FR-8 | Si hay 1–9 exactos, mostrar solo esos + mensaje de catálogo limitado (no rellenar). |

## Acceptance criteria

- AC-1: Con dataset local configurado, búsqueda `2/1/1/1/0/0/0/0` devuelve ≤10 candidatos **exactos** con preview servible.
- AC-2: Selección lleva la planta a `ready_for_review` (single-floor) o `source_configured` (multifloor).
- AC-3: No queda código activo que llame a OpenAI ni `ImageGeneratorAdapter`.
- AC-4: Perfil con 0 exactos devuelve lista vacía (no candidatos parciales).
- AC-5: Perfil con 3 exactos devuelve exactamente 3 candidatos (no 10).
- AC-6: Tests API + UI actualizados; `global_source_type` es `"catalog"`.

## Success metrics

- 0 referencias a generación AI en el flujo de planos.
- Tiempo de búsqueda p95 < 3s con índice cacheado (scan full ~6s hoy en ~5000 SVG).

## Risks and assumptions

| Riesgo | Mitigación |
|--------|------------|
| Licencia CC BY-NC 4.0 | Nota en código/respuesta; confirmar uso comercial |
| Scan lento sin índice | Singleton cache en memoria al startup |
| Confusión con flujo `template` | Documentar: CubiCasa → upload, template → matrices |

---

# 2. Technical Analyst

## Current behavior (confirmed)

```
FloorSetupStep (globalSource === "generated")  ← ELIMINAR
  → reemplazar por globalSource === "catalog"

FloorSetupStep (globalSource === "catalog")
  → POST /api/projects/{id}/floors/{floor_id}/catalog-floorplans
  → CatalogFloorplanService.search_candidates()   ← renombrar desde GeneratedFloorplanService
  → cubicasa_floorplan_search (exact only, limit 10)
  → Persist CatalogFloorplanCandidate en DB

  → POST .../catalog-floorplans/{candidate_id}/select
  → leer F1_scaled.png del sample_id
  → UploadService.create_upload(PNG)
  → FloorService.mark_floor_upload_configured()
  → (single floor) FloorBatchService.maybe_auto_process_single_floor()
```

**Código AI a eliminar** (no dejar muerto):

- `ImageGeneratorAdapter` / `OpenAiImageGenerationError` en deps del flujo de planos
- `apps/api/app/services/floorplan_prompt_builder.py`
- Config `FLOORPLAN_IMAGE_*` y rate limit de generación (si solo servía AI)
- Router/handlers de `/generated-floorplans`
- Referencias `"generated"` en `GLOBAL_SOURCE_TYPES`, types web, tests

POC aislado (no integrado):

```
apps/api/app/catalog/floorplan_templates/cubicasa_dataset_poc.py
  → index model.svg bajo data_root
  → counts_from_space_types(), weighted_distance()
  → search_cubicasa_dataset() → top N
```

**Distinción crítica:**

| Flujo | Post-select | Servicio |
|-------|-------------|----------|
| `template` | Matrices + review directo | `TemplateFloorplanService` |
| `catalog` (nuevo) | Upload + OCR pipeline | `UploadService` |
| ~~`generated`~~ | **Eliminado** | — |

## Relevant files

| Capa | Archivo | Rol |
|------|---------|-----|
| POC | `apps/api/app/catalog/floorplan_templates/cubicasa_dataset_poc.py` | Index, rank, search |
| POC tests | `apps/api/tests/test_cubicasa_dataset_poc.py` | Unit tests matcher |
| Service | `apps/api/app/services/generated_floorplan_service.py` | Renombrar → `catalog_floorplan_service.py` |
| Router | `apps/api/app/routers/generated_floorplans.py` | Renombrar → `catalog_floorplans.py` |
| Schemas | `apps/api/app/schemas/generated_floorplans.py` | Renombrar → `catalog_floorplans.py` |
| Prompt (eliminar) | `apps/api/app/services/floorplan_prompt_builder.py` | **Borrar** |
| Config | `apps/api/app/config.py` | Quitar `FLOORPLAN_IMAGE_*`; agregar `CUBICASA_*` |
| UI form | `apps/web/src/components/journey/GeneratedFloorplanForm.tsx` | Renombrar → `CatalogFloorplanForm.tsx` |
| UI step | `apps/web/src/components/journey/FloorSetupStep.tsx` | `"catalog"` en segmented control |
| UI referencia | `apps/web/src/components/journey/FloorSetupComponents.tsx` | `TemplateFloorplanSelector` (patrón UX) |
| Types | `apps/web/src/lib/types.ts` | `"catalog"` reemplaza `"generated"` |
| API client | `apps/web/src/lib/api.ts` | `searchCatalogFloorplans`, `selectCatalogFloorplan` |
| Tests API | `apps/api/tests/test_generated_floorplans.py` | Renombrar → `test_catalog_floorplans.py` |
| Tests UI | `apps/web/src/components/journey/FloorSetupStep.test.tsx` | Component |
| Migration | nueva alembic | `generated` → `catalog` en DB |

## POC exports reutilizables

De `cubicasa_dataset_poc.py`:

- `ENVIRONMENT_COUNT_KEYS` — 8 campos
- `MATCH_WEIGHTS`, `ROOM_TYPE_TO_COUNT_KEY`, `IGNORED_SPACE_TYPES`
- `CubiCasaPlan`, `CubiCasaSearchResult`
- `counts_from_space_types()`, `weighted_distance()`, `match_quality_for()`, `match_explanation_for()`
- `index_all_plans(data_root)`, `search_cubicasa_dataset(...)`

Campos de salida del POC (nomenclatura corregida):

- `matched_count_fields` — cuántos de los 8 campos coinciden (no "exact_matches" de planos)
- `total_candidates_found` — total de exactos en el dataset (puede ser >10)
- `variants_returned` — cuántos exactos se devuelven (`min(total_exact, 10)`)

## Recommended approach

### A. Backend

1. **Nuevo módulo productivo** (extraer del POC):

   ```
   apps/api/app/services/cubicasa_floorplan_search.py
   ```

   - `get_index(data_root: Path) -> list[CubiCasaPlan]` con cache singleton
   - `search_plans(requested_counts, *, limit=10, exact_only=True) -> CubiCasaSearchSummary`
   - Invalidar/rebuild cache si cambia `data_root` o mtime del directorio

2. **Config** en `Settings` (`apps/api/app/config.py`):

   ```python
   cubicasa_data_root: Path = Field(
       default=Path(".data/cubicasa5k/cubicasa5k"),
       alias="CUBICASA_DATA_ROOT",
   )
   cubicasa_search_limit: int = Field(default=10, alias="CUBICASA_SEARCH_LIMIT")
   ```

3. **Refactor / renombrar servicio** (`CatalogFloorplanService.search_candidates()`):

   - Validar `cubicasa_data_root` existe → si no, `CatalogFloorplanUnavailableError`
   - Llamar `search_plans(..., exact_only=True, limit=10)`
   - Persistir candidatos en DB con `sample_id`
   - Previews vía endpoint dedicado (ver abajo)

4. **Refactor `select_candidate()`**:

   - Resolver `{data_root}/{sample_id}/F1_scaled.png`
   - Leer bytes del filesystem (path traversal safe: sample_id no puede contener `..`)
   - `UploadService.create_upload(...)` — reutilizar líneas 195-220 actuales
   - Mantener expiración/TTL de candidatos pendientes si se sigue usando DB

5. **Nuevo endpoint preview**:

   ```
   GET /api/cubicasa-floorplans/{sample_id}/preview
   ```

   - `sample_id` = `{colorful|high_quality}/{numeric_id}` URL-encoded
   - Validar path resuelto está bajo `cubicasa_data_root`
   - Servir `F1_scaled.png` como `image/png`
   - Patrón similar a `apps/api/app/routers/catalog_templates.py`

6. **Schemas** (`catalog_floorplans.py`):

   Request:

   ```python
   class CatalogFloorplanSearchRequest(BaseModel):
       dormitorios: int = Field(ge=0, le=10)
       banos: int = Field(ge=0, le=10)
       cocina: int = Field(default=1, ge=0, le=1)
       living_comedor: int = Field(default=1, ge=0, le=1)
       lavadero: int = Field(default=0, ge=0, le=1)
       cochera: int = Field(default=0, ge=0, le=1)
       oficina_escritorio: int = Field(default=0, ge=0, le=1)
       otros: int = Field(default=0, ge=0, le=3)
   ```

   Response:

   ```python
   class CatalogFloorplanSearchResponse(BaseModel):
       search_id: UUID
       limit: int
       total_candidates_found: int   # exactos totales en dataset
       variants_returned: int        # exactos devueltos (≤ limit)
       coverage_status: Literal["full", "partial", "none"]
       candidates: list[CatalogFloorplanCandidateResponse]

   class CatalogFloorplanCandidateResponse(BaseModel):
       candidate_id: UUID
       rank: int
       sample_id: str
       preview_url: str
       environment_counts: dict[str, int]
       match_quality: str            # siempre "exact" en v1
       match_explanation: str
   ```

7. **Router** (`catalog_floorplans.py`):

   - Sin handlers de OpenAI
   - Mensaje 500: "Floor plan search failed"

8. **Migración DB**:

   - Alembic: renombrar tabla/modelo `generated_floorplan_candidate` → `catalog_floorplan_candidate` (o alter in place)
   - Backfill: `UPDATE projects SET global_source_type = 'catalog' WHERE global_source_type = 'generated'`
   - Actualizar `GLOBAL_SOURCE_TYPES`: reemplazar `"generated"` por `"catalog"`
   - Actualizar `floor_batch_service`: tratar `catalog` igual que trataba `upload`/`generated` para auto-process

### B. Ranking algorithm (exact only)

1. Calcular `distance` ponderada para todos los planos indexados.
2. **Filtrar** solo `distance == 0` (coincidencia exacta en los 8 conteos).
3. Ordenar exactos `(sample_id ASC)` para determinismo.
4. Tomar `[:limit]` (máximo 10).
5. **No rellenar** con planos de distancia > 0.

`coverage_status`:

- `full`: `variants_returned == 10` (hay ≥10 exactos en catálogo)
- `partial`: `0 < variants_returned < 10` (catálogo tiene exactos pero menos de 10 — **no** significa match parcial)
- `none`: `variants_returned == 0`

### C. Frontend

1. **`CatalogFloorplanForm.tsx`** (renombrar desde `GeneratedFloorplanForm.tsx`):

   - 8 inputs numéricos (copiar layout de `FloorSetupComponents.tsx`)
   - Eliminar: m², kitchen_type, description
   - CTA: "Buscar planos" / "Buscando planos..."
   - Grid con N cards (N = exactos devueltos, ≤10)
   - Mensaje si `0 < N < 10`: "Encontramos N planos para esta combinación. El catálogo tiene opciones limitadas para este perfil."
   - **No** mostrar `match_explanation` de diffs (todos son exactos)

2. **`FloorSetupStep.tsx`**:

   - Segmented control: `"generated"` → `"catalog"`, label "Buscar plano"
   - Handlers/API renombrados

3. **`types.ts`**:

   ```typescript
   export type FloorplanSourceType = "upload" | "drawn" | "catalog";

   export type CatalogFloorplanFormValues = {
     dormitorios: number;
     banos: number;
     cocina: number;
     living_comedor: number;
     lavadero: number;
     cochera: number;
     oficina_escritorio: number;
     otros: number;
   };

   export type CatalogFloorplanCandidate = {
     candidate_id: UUID;
     rank: number;
     sample_id: string;
     preview_url: string | null;
     environment_counts?: Record<string, number>;
     match_quality: "exact";
     match_explanation?: string;
   };

   export type CatalogFloorplanSearchResponse = {
     search_id: UUID;
     limit: number;
     total_candidates_found: number;
     variants_returned: number;
     coverage_status: "full" | "partial" | "none";
     candidates: CatalogFloorplanCandidate[];
   };
   ```

4. **`api.ts`**: actualizar payload/response types.

### D. Tests

| Test | Archivo | Qué valida |
|------|---------|------------|
| Exact only, ≤10 | `test_catalog_floorplans.py` | 3 exactos → 3 devueltos, no 10 |
| Zero exactos | `test_catalog_floorplans.py` | lista vacía, `coverage_status: none` |
| Select creates upload | `test_catalog_floorplans.py` | PNG → upload válido |
| Unavailable without data_root | nuevo | 503 |
| No OpenAI code path | grep/tests | sin referencias activas |
| Index cache | `test_cubicasa_floorplan_search.py` | correctness |
| POC regression | `test_cubicasa_dataset_poc.py` | mantener verde |
| UI copy + fields | `FloorSetupStep.test.tsx` | "Buscar plano", `"catalog"`, 8 campos |

### E. Env / ops

```bash
# .env
CUBICASA_DATA_ROOT=/home/leandrossi/dev/floorplan2/.data/cubicasa5k/cubicasa5k
CUBICASA_SEARCH_LIMIT=10
```

- Agregar a `.env.example`
- Confirmar `.data/` en `.gitignore`
- README dev: descargar zip de [Zenodo 2613548](https://zenodo.org/record/2613548) y extraer

## Validation plan

```bash
# 1. Unit tests
cd apps/api && pytest tests/test_cubicasa_dataset_poc.py tests/test_catalog_floorplans.py -q

# 2. Smoke POC (manual)
PYTHONPATH=apps/api python -m app.catalog.floorplan_templates.cubicasa_dataset_poc \
  --data-root .data/cubicasa5k/cubicasa5k \
  --dormitorios 2 --banos 1 --cocina 1 --living-comedor 1 \
  --limit 10 --exact-only

# 3. API smoke (con server up)
curl -X POST "http://localhost:8000/api/projects/{project_id}/floors/{floor_id}/catalog-floorplans" \
  -H "Content-Type: application/json" \
  -d '{"dormitorios":2,"banos":1,"cocina":1,"living_comedor":1,"lavadero":0,"cochera":0,"oficina_escritorio":0,"otros":0}'

# 4. Preview
curl -I "http://localhost:8000/api/cubicasa-floorplans/high_quality%2F13137/preview"

# 5. UI
# FloorSetupStep → Buscar plano → grid 10 → Usar este plano → ready_for_review
```

---

# 3. Frontend UX Engineer

## User flow

```
Elegir origen → [Subir | Dibujar | Buscar plano]
  → Completar 8 conteos de ambientes
  → [Buscar planos]
  → Grid 1–10 previews
  → [Usar este plano]
  → Continuar a revisar
```

## State inventory

| Estado | Comportamiento |
|--------|----------------|
| idle | Form visible, sin resultados |
| searching | Botón disabled, "Buscando planos..." |
| results | Grid con N cards (N ≤ 10) |
| partial | `0 < N < 10` exactos: mensaje "catálogo limitado" (no matches parciales) |
| none | Empty state con `role="status"` |
| selecting | Botón "Procesando..." |
| configured | Planta locked, CTA deshabilitado |

## Component changes

| Archivo | Acción |
|---------|--------|
| `CatalogFloorplanForm.tsx` | 8 conteos, CTA "Buscar planos", mensaje N<10 |
| `FloorSetupStep.tsx` | Source `"catalog"`, label "Buscar plano" |
| `types.ts` | Nuevos shapes |
| `api.ts` | Payload 8 conteos |
| Estilos | Reutilizar `templateSelector`, `templateResults`, `templateCard` |

## UX copy (es-AR)

| Antes | Después |
|-------|---------|
| Generar plano | Buscar plano |
| Generando planos... | Buscando planos... |
| Generar de nuevo | Buscar de nuevo |
| Completá los datos... optimizados para detección automática | Indicá cuántos ambientes tiene la vivienda y te mostramos planos reales del catálogo. |
| Candidato N | Plano candidato {rank} — {match_quality} (en alt) |

## Accessibility

- `role="status"` en mensajes de cobertura/vacío.
- `alt` descriptivo en previews.
- Grid navegable por teclado (mismo patrón que templates).
- No depender solo del color para match quality.

## Responsive

- Grid `templateResults` ya es responsive; validar con 10 cards en mobile.

## No hacer

- No reintroducir m² / cocina abierta / descripción en v1.
- No conectar al selector de templates procedural.
- No rellenar resultados con matches parciales.
- No mantener código AI "por si acaso".

---

# 4. Implementation Engineer — Checklist

## Fase 1 — Backend (prioridad)

- [ ] Crear `apps/api/app/services/cubicasa_floorplan_search.py` (extraer del POC, `exact_only=True`)
- [ ] Agregar `CUBICASA_DATA_ROOT` y `CUBICASA_SEARCH_LIMIT` a `Settings`
- [ ] Renombrar/refactor servicio → `CatalogFloorplanService`
- [ ] Renombrar router/schemas → `catalog_floorplans`
- [ ] Migración alembic: `generated` → `catalog` (projects + tabla candidatos)
- [ ] Actualizar `GLOBAL_SOURCE_TYPES` y `floor_batch_service`
- [ ] Refactor `select_candidate` → leer `F1_scaled.png` por `sample_id`
- [ ] Crear router preview: `GET /api/cubicasa-floorplans/{sample_id}/preview`
- [ ] Índice cacheado en memoria
- [ ] **Eliminar** `floorplan_prompt_builder.py`, deps OpenAI del flujo, config `FLOORPLAN_IMAGE_*`
- [ ] **Eliminar** router `/generated-floorplans` y archivos viejos
- [ ] Actualizar tests → `test_catalog_floorplans.py`
- [ ] 503 si `data_root` no existe

## Fase 2 — Frontend

- [ ] Renombrar/refactor `CatalogFloorplanForm` (8 conteos, CTA "Buscar planos")
- [ ] Parsear `total_candidates_found`, `coverage_status`, `limit`
- [ ] Grid con N exactos (≤10); mensaje si N<10
- [ ] `FloorSetupStep`: source `"catalog"`, label "Buscar plano"
- [ ] Actualizar `types.ts` + `api.ts` (eliminar `"generated"`)
- [ ] Actualizar `FloorSetupStep.test.tsx`

## Fase 3 — Limpieza / ops

- [ ] `.env.example` con `CUBICASA_DATA_ROOT`; quitar vars de imagen AI
- [ ] Verificar `.gitignore` para `.data/`
- [ ] Comentario licencia CC BY-NC en módulo CubiCasa
- [ ] Grep repo: 0 referencias activas a `generated` floorplan / OpenAI image gen

## Orden sugerido

1. Service + tests backend (sin UI).
2. Preview endpoint.
3. UI swap.
4. Smoke manual con dataset local.

---

# Prompt para nuevo agente

Copiar y pegar en un chat nuevo:

```text
implementation-engineer

Implementá el reemplazo completo del flujo "Generar plano" por búsqueda CubiCasa5K local.

Leé el handoff completo en docs/CUBICASA_REPLACE_GENERATED_HANDOFF.md (rev. 2) antes de codear.

Contexto clave:
- POC: apps/api/app/catalog/floorplan_templates/cubicasa_dataset_poc.py
- Dataset: .data/cubicasa5k/cubicasa5k (model.svg + F1_scaled.png)
- Eliminar generación AI por completo (OpenAI, prompt builder, /generated-floorplans)
- Renombrar source type: "generated" → "catalog"
- Endpoints: /catalog-floorplans
- Match: SOLO exactos (distance==0), máximo 10; si hay 3 exactos, devolver 3
- Post-select: UploadService (PNG), NO TemplateFloorplanService

Entregables:
1. Backend: cubicasa_floorplan_search + CatalogFloorplanService + migration + preview endpoint
2. Frontend: CatalogFloorplanForm + FloorSetupStep (source "catalog")
3. Tests actualizados + eliminación de código AI muerto

Constraints:
- CUBICASA_SEARCH_LIMIT=10
- exact_only=True siempre
- Sin rellenar con matches parciales
- Licencia CC BY-NC: comentario en código

Preguntame cualquier duda bloqueante antes de asumir defaults no documentados.
```

---

# Appendix: Current vs target API contract

## Request — antes

```json
{
  "dormitorios": 2,
  "banos": 1,
  "square_meters_approx": 80,
  "kitchen_type": "open",
  "has_lavadero": false,
  "has_cochera": false,
  "has_oficina": false,
  "has_otros": false,
  "description": null
}
```

## Request — después

```json
{
  "dormitorios": 2,
  "banos": 1,
  "cocina": 1,
  "living_comedor": 1,
  "lavadero": 0,
  "cochera": 0,
  "oficina_escritorio": 0,
  "otros": 0
}
```

## Response — después (ejemplo, 10 exactos)

```json
{
  "search_id": "uuid",
  "limit": 10,
  "total_candidates_found": 138,
  "variants_returned": 10,
  "coverage_status": "full",
  "candidates": [
    {
      "candidate_id": "uuid",
      "rank": 1,
      "sample_id": "high_quality/13137",
      "preview_url": "/api/cubicasa-floorplans/high_quality%2F13137/preview",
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
      "match_quality": "exact",
      "match_explanation": "Coincidencia exacta en todos los ambientes."
    }
  ]
}
```

## Response — ejemplo con catálogo limitado (3 exactos)

```json
{
  "search_id": "uuid",
  "limit": 10,
  "total_candidates_found": 3,
  "variants_returned": 3,
  "coverage_status": "partial",
  "candidates": [ "...3 items..." ]
}
```

---

# Appendix: Archivos a eliminar o reemplazar

**Eliminar:**

- `apps/api/app/services/floorplan_prompt_builder.py`
- `apps/api/app/routers/generated_floorplans.py` (reemplazar por catalog)
- `apps/api/app/schemas/generated_floorplans.py` (reemplazar por catalog)
- Adapters/deps de `ImageGeneratorAdapter` si solo servían floorplan gen
- Config env `FLOORPLAN_IMAGE_*` si no se usa en otro lugar

**No tocar:**

- `apps/api/app/services/floorplan_template_import_service.py`
- `apps/api/app/routers/template_floorplans.py`
- Pipeline de matrices / `TemplateFloorplanService`
