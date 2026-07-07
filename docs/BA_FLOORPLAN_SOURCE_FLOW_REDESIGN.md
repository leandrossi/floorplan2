# BA: Rediseño del paso de carga de planos (floor count → método → configuración)

Date: 2026-06-30

Status: **ready for implementation**

Related:

- `docs/TA_FLOORPLAN_SOURCE_FLOW_REDESIGN.md` — análisis técnico
- `docs/UX_FLOORPLAN_SOURCE_FLOW_REDESIGN.md` — especificación UX
- `docs/BA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` — multi-floor + ejemplos (template catalog)
- `docs/CUBICASA_REPLACE_GENERATED_HANDOFF.md` — búsqueda CubiCasa local (flujo `generated`)
- Análisis dataset multi-planta (conversación 2026-06-30)

Audience: product, UX, implementation-engineer

---

## Problem statement

El paso `upload` del wizard presenta primero **cómo** cargar el plano (subir / dibujar) y relega multi-planta y catálogo a un botón aparte (**"Multiple floors or examples"**) con distinto look & feel. Eso rompe la jerarquía mental del usuario y oculta la tercera opción (buscar en base CubiCasa).

El cliente debe poder:

1. Declarar si la vivienda tiene **1, 2 o 3 plantas**.
2. Elegir **uno de tres métodos** con igual peso visual: subir archivo, dibujar, o elegir plano del catálogo.
3. Completar la configuración **por planta** según el método elegido.

Hoy el flujo mezcla un camino simple (1 planta, upload/draw) con un camino extendido (`FloorSetupStep`) activado por un botón secundario, y CubiCasa no respeta el número de plantas del proyecto.

---

## Users and jobs

| Usuario | Job |
|---------|-----|
| Cliente self-serve | "Tengo 2 pisos; quiero subir un archivo por piso y seguir." |
| Cliente sin plano | "No tengo archivo; quiero un plano real del catálogo que encaje con mi casa." |
| Ventas asistida | Configurar rápido 1–3 plantas con el mismo método para todo el proyecto. |

---

## Current state (as-built)

### 1. Dos pantallas distintas en el mismo step `upload`

| Componente | Cuándo se muestra | Comportamiento |
|------------|-------------------|----------------|
| `UploadStep` en `PlanJourney.tsx` | `project.floors.length === 0` y `extendedSetup === false` | Segmented: "Upload file or photo" \| "Draw from scratch". Botón aparte: "Multiple floors or examples" → activa `FloorSetupStep`. |
| `FloorSetupStep` | `extendedSetup` o `floors.length > 0` | Pregunta plantas → origen global → config por planta activa. |

**Screenshot / producción:** el botón "Multiple floors or examples" usa `variant="secondary"` pero vive fuera del `segmented`, en `styles.actions`, por eso se ve como CTA sólido negro y no como tab peer de Upload/Draw.

### 2. Orden del flujo actual vs deseado

| Paso | Actual (`UploadStep`) | Actual (`FloorSetupStep`) | Deseado |
|------|----------------------|---------------------------|---------|
| 1 | Método (upload/draw) | Cantidad de plantas | **Cantidad de plantas** |
| 2 | Archivo o lienzo (solo 1 planta implícita) | Método global (upload/draw/buscar) | **Método (3 opciones)** |
| 3 | — | Config por planta (tabs) | **Config por planta** |

### 3. Tres opciones de origen

| Opción | UI actual | Backend `global_source_type` | Notas |
|--------|-----------|------------------------------|-------|
| Subir archivo | Upload tab (1 piso) o tab por planta en extended | `upload` | Extended ya pide archivo por planta. Simple path sube 1 archivo sin crear `project_floors`. |
| Dibujar | Draw tab (1 piso) o lienzo por planta | `drawn` | Igual que upload. |
| Catálogo CubiCasa | Solo en extended, label "Buscar plano" (`generated`) | `generated` | Búsqueda por 8 conteos; **no filtra por `floor_count`**; select usa solo `F1_scaled.png`. |

### 4. Modelo de datos

- `projects.global_source_type`: **un solo origen para todo el proyecto** (no permite mezclar upload en PB y draw en PA).
- `project_floors[]`: una fila por planta; `status` por planta (`pending_source` → `source_configured` → `ready_for_review`).
- CubiCasa index: un `sample_id` puede contener `Floor-1`…`Floor-N` en `model.svg` y PNGs `F1_scaled.png`…`FN_scaled.png`.

### 5. Dataset CubiCasa (hecho verificado)

| Plantas en sample | Cantidad | % |
|-------------------|----------|---|
| 1 | 3992 | 79.8% |
| 2 | 899 | 18.0% |
| 3 | 106 | 2.1% |
| 4 | 3 | 0.1% |

- Identificación: grupos `id="Floor-N"` + `class="Floorplan Floor-N"` en `model.svg`.
- Parser actual (`cubicasa_dataset_poc.py`): **mezcla todos los `Space` de todas las plantas** en un solo perfil de 8 conteos.
- Select actual: siempre `F1_scaled.png`, aunque el sample sea multi-planta.

### 6. Brechas críticas

1. **Jerarquía UX incorrecta** — método antes que cantidad de plantas en el camino principal.
2. **Tercera opción oculta y mal estilada** — no es peer visual de Upload/Draw.
3. **Doble implementación** — `UploadStep` simple vs `FloorSetupStep` extended; el usuario de 1 planta nunca ve floor count explícito (asume 1).
4. **CubiCasa desalineado con multi-planta** — búsqueda con conteos merged; no filtra `floor_count`; no asigna `F2`/`F3` al seleccionar.
5. **Conflicto con BA previo** — `BA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` pedía origen **por planta** independiente; implementación usa `global_source_type` único (decisión vigente hasta este rediseño).

---

## Product decisions (confirmed 2026-06-30)

| Tema | Decisión | Alternativa descartada |
|------|----------|------------------------|
| Orden del wizard | Siempre: **plantas → método → configuración** | Método antes que plantas |
| Tercer tab (EN) | **Floor plan catalog** | "Search catalog", "Choose from catalog" |
| Tercer tab (ES) | **Catálogo de planos** | — |
| Tres métodos | Mismo control segmentado de 3 ítems | Botón "Multiple floors or examples" |
| Origen por proyecto | **Un método para todas las plantas** | Mezclar upload + catálogo entre plantas (v2) |
| Componente UI | **Un solo flujo unificado** (`FloorSetupStep` evolucionado); eliminar bifurcación `UploadStep` / `extendedSetup` | Mantener fast-path `UploadStep` separado |
| CubiCasa 1 planta | Samples con `floor_count == 1`; conteos de esa planta | Merge de todo el SVG |
| CubiCasa 2–3 plantas | **Un solo Search** con tabs de 8 conteos por planta; match exacto en **cada** planta del sample; select asigna `F1…FN` | Buscar planta por planta con samples distintos |
| Preview multi-planta en cards | **Grid** de thumbnails por piso dentro de cada card candidata | Carousel, imagen compuesta |
| Template procedural | **Fuera de este flujo** | 4ta opción en el segmented |

**Risk (accepted):** catálogo útil para 3 plantas con match exacto per-floor es pequeño (~106 samples base; menos tras filtrar). Mostrar mensaje de cobertura limitada; no rellenar con samples de 1 piso.

---

## In scope

- Unificar el paso `upload` en **un solo flujo** (eliminar bifurcación `extendedSetup` / `UploadStep` vs `FloorSetupStep` para nuevos proyectos).
- Paso 1: selector **1 | 2 | 3** plantas (siempre visible al entrar al step).
- Paso 2: segmented control de **3 opciones** con mismo estilo:
  - Upload file or photo
  - Draw from scratch
  - **Floor plan catalog** (CubiCasa; copy ES: "Catálogo de planos")
- Paso 3 según método y `floor_count`:
  - **Upload:** un file picker por planta (tabs si N > 1).
  - **Draw:** preparar lienzo por planta (tabs si N > 1).
  - **Catalog:** búsqueda y selección alineada al número de plantas (ver FR-CAT).
- Corregir estilos: el tercer método **no** es un botón suelto en `actions`.
- Persistir `floor_count` vía `PUT /floors` antes de elegir método.
- Mantener `global_source_type` (`upload` | `drawn` | `generated`).
- CTA de continuación deshabilitado hasta que **todas** las plantas estén `source_configured` (multi) o auto-avance si 1 planta y `ready_for_review`.

## Out of scope (v1)

- Más de 3 plantas.
- Mezclar métodos distintos por planta (upload + draw en el mismo proyecto).
- Template procedural / matrices 40×40 en este paso.
- Match fuzzy CubiCasa como fallback principal.
- Migración de proyectos legacy en progreso.
- Cambiar pasos posteriores (plan-validation, room-naming, etc.) salvo lo necesario para multi-planta ya existente.

---

## Functional requirements

### FR-FLOW: Orquestación del step

| ID | Requisito |
|----|-----------|
| FR-FLOW-1 | Al entrar a `upload` sin plantas configuradas, el usuario ve primero la pregunta de cantidad de plantas (1, 2, 3). |
| FR-FLOW-2 | Tras confirmar cantidad, el sistema crea `project_floors` y muestra el selector de método (3 opciones). |
| FR-FLOW-3 | El usuario no puede elegir método hasta que `floor_count` esté persistido. |
| FR-FLOW-4 | Tras elegir método, el usuario configura cada planta (switcher de tabs si N > 1). |
| FR-FLOW-5 | Con 1 planta y upload/draw exitoso, el wizard avanza a `plan-validation` como hoy. |
| FR-FLOW-6 | Con 2–3 plantas, el usuario debe completar todas las plantas antes del batch / continuar a revisar. |

### FR-UI: Presentación

| ID | Requisito |
|----|-----------|
| FR-UI-1 | Los tres métodos usan el mismo componente visual (`segmented` / tabs), no un botón suelto. |
| FR-UI-2 | No existe el copy "Multiple floors or examples" como entrada separada. |
| FR-UI-3 | El subtítulo del step refleja los tres caminos (upload, draw, catalog). |
| FR-UI-4 | Cada planta muestra label (`Planta baja`, `Planta 1`, …) y estado (pendiente / listo). |

### FR-UPLOAD: Subir archivo

| ID | Requisito |
|----|-----------|
| FR-UP-1 | Con N plantas, hay N controles de archivo (uno por planta activa en el tab). |
| FR-UP-2 | Cada upload valida tipo y tamaño (20 MB) independientemente. |
| FR-UP-3 | Un upload exitoso marca solo esa planta como `source_configured`. |
| FR-UP-4 | Reemplazar archivo en una planta invalida resultados previos de esa planta (comportamiento existente). |

### FR-DRAW: Dibujar

| ID | Requisito |
|----|-----------|
| FR-DR-1 | Con N plantas, cada planta tiene su propio lienzo (preset small/medium/large por planta o global — **default: global**). |
| FR-DR-2 | "Preparar lienzo" actúa sobre la planta activa únicamente. |
| FR-DR-3 | El usuario puede alternar tabs y preparar plantas en cualquier orden. |

### FR-CAT: Catálogo CubiCasa

| ID | Requisito |
|----|-----------|
| FR-CAT-1 | El índice CubiCasa expone `floor_count` por sample (conteo de `Floor-N` en SVG). |
| FR-CAT-2 | Los conteos de ambientes se calculan **por planta**, no merged. |
| FR-CAT-3 | Si el proyecto tiene N plantas, la búsqueda solo considera samples con `floor_count == N`. |
| FR-CAT-4 | **N = 1:** el usuario ingresa 8 conteos; búsqueda exacta; hasta 10 candidatos; preview `F1_scaled.png`. |
| FR-CAT-5 | **N = 2 o 3:** formulario con **tabs de conteos por planta** y **un solo CTA "Search"**; la búsqueda exige match exacto en **cada planta** del sample; hasta 10 candidatos multi-planta. |
| FR-CAT-6 | Al seleccionar un candidato multi-planta, el sistema sube `F{k}_scaled.png` a la planta `k` vía `UploadService` (una upload por floor). |
| FR-CAT-7 | Cada card candidata multi-planta muestra un **grid de previews** (una miniatura por piso, etiquetada). Preview endpoint: `GET .../preview?floor={n}` o segmento de path. |
| FR-CAT-8 | Si no hay candidatos exactos, empty state con sugerencia de ajustar conteos o usar upload/draw. |
| FR-CAT-9 | Licencia CC BY-NC: nota visible en UI del catálogo (footer o tooltip). |

### FR-BE: Backend

| ID | Requisito |
|----|-----------|
| FR-BE-1 | `GeneratedFloorplanSearchRequest` incluye `floor_profiles: list[FloorEnvironmentCounts]` ordenado por `floor_index` (longitud = `project.floor_count`). |
| FR-BE-2 | Respuesta de búsqueda incluye `sample_floor_count` y `preview_urls: list[str]` (una URL por piso del sample). |
| FR-BE-3 | `select_candidate` con sample multi-planta configura todas las plantas del proyecto en una transacción; falla atomically si falta algún PNG. |
| FR-BE-4 | Candidatos pendientes expiran como hoy (TTL). |

---

## Non-functional requirements

| ID | Requisito |
|----|-----------|
| NFR-1 | Índice CubiCasa cacheado; rebuild incluye `floor_count` y conteos per-floor. |
| NFR-2 | Búsqueda p95 < 3s con índice warm (mismo target que handoff CubiCasa). |
| NFR-3 | Sin llamadas OpenAI en el flujo de catálogo. |
| NFR-4 | Proyectos de 1 planta no cargan UI multi-planta innecesaria más allá del selector inicial. |

---

## Acceptance criteria

### Flujo general

- **AC-1:** Usuario nuevo en `upload` ve primero selector 1/2/3 plantas; no ve upload/draw antes de confirmar.
- **AC-2:** Tras elegir 2 plantas y "Upload", ve tabs con dos file pickers; subir ambos archivos deja las dos plantas en `source_configured`.
- **AC-3:** Los tres métodos se ven como peers en un único segmented control (sin botón negro aparte).
- **AC-4:** No queda copy "Multiple floors or examples" en producción.

### CubiCasa

- **AC-5:** Proyecto 1 planta + catálogo: solo aparecen samples con 1 piso; conteos no incluyen ambientes de otros pisos inexistentes.
- **AC-6:** Proyecto 2 plantas + catálogo: un Search con tabs de conteos; resultados solo samples de 2 pisos; cada card muestra **grid** de 2 previews etiquetados.
- **AC-7:** Select de sample 2-pisos crea 2 uploads válidos y ambas plantas pasan a `source_configured` / batch-ready.
- **AC-8:** Proyecto 3 plantas con 0 matches exactos muestra empty state, no samples de 1 piso.

### Regresión

- **AC-9:** 1 planta + upload archivo sigue llegando a `plan-validation` en un solo paso.
- **AC-10:** 1 planta + draw sigue funcionando.
- **AC-11:** Tests E2E `multifloor-template.spec.ts` actualizados (ya no dependen del botón "Multiple floors or examples").

---

## Success metrics

| Métrica | Señal |
|---------|-------|
| `web_floorplan_source_selected` | Propiedad: `floor_count`, `source_type` |
| `web_catalog_search` | `floor_count`, `variants_returned`, `coverage_status` |
| `web_catalog_select` | `floor_count`, `sample_id` |
| Drop-off en step upload | Comparar antes/después del rediseño |
| % catálogo en proyectos 2–3 plantas | Esperado bajo al inicio (catálogo limitado) |

---

## Risks and assumptions

| Riesgo | Mitigación |
|--------|------------|
| Catálogo 2–3 plantas muy chico con match exacto per-floor | Mensaje de cobertura; métricas; iteración con match relajado |
| Unificación rompe happy path 1 planta | Mantener auto-process single floor; tests de regresión |
| Copy EN/ES mezclado | Ticket de unificación de i18n |
| `global_source_type` único vs BA original per-floor source | Documentar decisión; v2 si negocio pide mezcla |
| Select multi-planta parcial falla | Transacción atómica en backend |

**Assumptions:**

- Un método por proyecto (no mix upload + catalog entre plantas).
- CubiCasa es el único "catálogo" en este step (no templates procedurales).
- `main_floor_index` sigue siendo 0 (planta baja) por defecto.

---

## Resolved decisions log

| Date | Topic | Decision |
|------|-------|----------|
| 2026-06-30 | Third tab EN copy | **Floor plan catalog** |
| 2026-06-30 | Multi-floor catalog search | **Single Search** with per-floor count tabs |
| 2026-06-30 | Multi-floor card preview | **Grid** of per-floor thumbnails |
| 2026-06-30 | UI architecture | **Unified component**; remove `UploadStep` / `extendedSetup` split |

---

## Suggested implementation phases

### Phase 1 — UX unificación (sin cambiar CubiCasa multi)

- Fusionar `UploadStep` + `FloorSetupStep` en flujo plantas → método → config.
- Tres tabs de método con mismo estilo.
- Eliminar botón "Multiple floors or examples".
- 1 planta: upload/draw como hoy.

### Phase 2 — CubiCasa `floor_count` aware

- Extender índice: `floor_count`, `counts_by_floor[]`.
- Búsqueda filtrada por N.
- Select multi: `F1…FN` → uploads.

### Phase 3 — QA y copy

- E2E, analytics, nota licencia, unificación EN/ES.

---

## Appendix A: Target user flow (mermaid)

```mermaid
flowchart TD
  A[Enter upload step] --> B[Select floor count 1/2/3]
  B --> C[Persist project_floors]
  C --> D{Select method}
  D -->|Upload| E[Per-floor file upload]
  D -->|Draw| F[Per-floor canvas setup]
  D -->|Catalog| G{CubiCasa search}
  G -->|N=1| H[8 counts → ≤10 singles]
  G -->|N>1| I[8 counts per floor → ≤10 multi-floor samples]
  H --> J[Select candidate]
  I --> J
  J --> K[Upload F1..FN to floors]
  E --> L{All floors configured?}
  F --> L
  K --> L
  L -->|N=1| M[plan-validation]
  L -->|N>1| N[Batch / continue to review]
```

## Appendix B: UX copy (es-AR, propuesto)

| Elemento | Copy |
|----------|------|
| Título paso 1 | ¿Cuántas plantas tiene la vivienda? |
| Título paso 2 | ¿Cómo querés cargar los planos? |
| Tab upload | Subir archivo |
| Tab draw | Dibujar |
| Tab catalog (ES) | Catálogo de planos |
| Tab catalog (EN) | Floor plan catalog |
| Subtítulo (EN) | Upload a file for each floor, draw each floor, or pick matching plans from our catalog. |
| Subtítulo (ES) | Podés subir un archivo por planta, dibujar cada una, o elegir planos del catálogo. |
| Catalog CTA | Search / Buscar planos |
| Catálogo N>1 empty | No encontramos una vivienda de {N} plantas con esa combinación. Probá ajustar los ambientes o subí tus planos. |

## Appendix C: Files likely impacted

| Capa | Archivo |
|------|---------|
| UI shell | `apps/web/src/components/journey/PlanJourney.tsx` (`UploadStep`) |
| UI setup | `apps/web/src/components/journey/FloorSetupStep.tsx` |
| UI form | `apps/web/src/components/journey/GeneratedFloorplanForm.tsx` |
| Styles | `apps/web/src/components/journey/Journey.module.css` |
| API client | `apps/web/src/lib/api.ts`, `types.ts` |
| Search | `apps/api/app/services/cubicasa_floorplan_search.py` |
| POC parser | `apps/api/app/catalog/floorplan_templates/cubicasa_dataset_poc.py` |
| Service | `apps/api/app/services/generated_floorplan_service.py` |
| Schemas | `apps/api/app/schemas/generated_floorplans.py` |
| Preview | `apps/api/app/routers/cubicasa_floorplans.py` |
| E2E | `apps/web/e2e/multifloor-template.spec.ts` |

---

## Handoff prompt (implementation-engineer)

```text
Implementar BA_FLOORPLAN_SOURCE_FLOW_REDESIGN.md Phase 1 + Phase 2.

Prioridad:
1. Unificar upload step: floor count → 3 métodos (mismo segmented) → config por planta.
2. Eliminar "Multiple floors or examples" y bifurcación extendedSetup.
3. CubiCasa: index floor_count + counts per floor; search filter; multi-floor select F1..FN.

Mantener global_source_type. No templates procedurales en este step.
```
