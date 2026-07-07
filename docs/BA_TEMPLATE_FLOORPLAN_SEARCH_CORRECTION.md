# Business Analyst Handoff: Corrección de Búsqueda de Ejemplos de Planos

Date: 2026-06-29

Status: ready for technical analysis

Related documents:

- `docs/BA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` — feature original (parcialmente superseded por este doc en búsqueda)
- `docs/UX_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` — UX original (parcialmente superseded)
- `docs/TA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` — análisis técnico del feature multi-piso/ejemplos
- `docs/QA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` — plan de QA existente

## Problem Statement

En la pantalla de selección de planos por ambientes (`FloorSetupStep` → `TemplateFloorplanSelector`), el usuario ingresa cantidades por piso (ej. plata baja: 1 dormitorio, 1 baño, 1 cocina, 1 living/comedor) y espera ver **solo planos que cumplan exactamente ese perfil**, diferenciados visualmente por su distribución.

El comportamiento actual no cumple esa expectativa:

1. **Búsqueda por similitud, no por filtro:** el backend rankea todos los templates por distancia ponderada y devuelve hasta 10 resultados, completando con coincidencias parciales cuando no hay suficientes exactas.
2. **Resultados engañosos:** aparecen cards con texto del tipo `Difiere en dormitorios 2 vs 1 pedidos` mezclados con exactos.
3. **Falsos exactos semánticos:** `Monoambiente` comparte los mismos `environment_counts` que un plano de 1 dormitorio y se etiqueta como coincidencia exacta.
4. **Catálogo insuficiente:** para el perfil `1/1/1/1/0/0/0` solo existen 2 templates exactos en el catálogo actual de 12 entradas.
5. **Presentación visual:** el usuario necesita comparar planos por imagen, no por texto descriptivo. La UI ya fue ajustada parcialmente para mostrar previews; el contrato de búsqueda exacta sigue pendiente.

## Users And Jobs

- **Cliente self-serve:** quiere elegir entre varios planos comparables que encajen con su vivienda, sin revisar opciones que no cumplen.
- **Ventas asistida:** necesita confianza rápida de que los ejemplos mostrados son intercambiables entre sí para la misma tipología.

## Confirmed Product Decisions

| Tema | Decisión |
|------|----------|
| Criterio de match | Coincidencia exacta en los 7 ambientes del MVP |
| Significado de `0` | El plano **no debe tener** ese ambiente (no significa “no me importa”) |
| Cantidad de resultados | Mostrar solo exactos; **no rellenar** hasta 10 con cercanos |
| Si hay menos de 10 exactos | Mostrar los disponibles + mensaje claro de catálogo limitado |
| Si hay 0 exactos | Empty state con guía para ajustar cantidades |
| Presentación principal | Imagen preview del plano; el label queda en `alt` para accesibilidad |
| Fallback “ver parecidos” | **Fuera de scope** en este slice |
| Alcance por piso | La búsqueda usa conteos del piso activo; el catálogo no distingue planta baja vs planta 1 |

## In Scope

- Cambiar la búsqueda de templates a filtro estricto por coincidencia exacta.
- Ajustar contrato API, matcher, tests y mensajes de UI acordes al nuevo comportamiento.
- Mantener y completar la presentación visual por preview image.
- Corregir metadata del catálogo para casos ambiguos (`Monoambiente` vs 1 dormitorio).
- Ampliar el catálogo seed donde haga falta para combinaciones frecuentes (decisión de contenido, no procedural).
- Actualizar documentación y tests de QA afectados.

## Out Of Scope

- Búsqueda fuzzy o ranking de similitud en el flujo principal.
- CTA separado “Ver opciones parecidas” (posible iteración futura).
- Generación procedural de planos.
- Taxonomía comercial o más de 3 pisos.
- Migración de proyectos existentes.

## Current Implementation Snapshot

Evidencia en repo al 2026-06-29:

| Área | Estado actual | Archivo(s) |
|------|---------------|------------|
| Matcher | Rankea por `weighted_distance`, devuelve top 10 sin filtrar exactos | `apps/api/app/services/floorplan_template_matcher.py` |
| Endpoint búsqueda | Llama `importer.search(..., limit=10)` | `apps/api/app/routers/template_floorplans.py` |
| Catálogo seed | 12 templates en `catalog.json` | `apps/api/app/catalog/floorplan_templates/catalog.json` |
| Previews PNG | 12 archivos en `previews/` | `apps/api/app/catalog/floorplan_templates/previews/` |
| Endpoint preview | Implementado: `GET /api/catalog/floorplan-templates/{id}/preview` | `apps/api/app/routers/catalog_templates.py` |
| UI resultados | Muestra `<img>` con preview; sin título ni `match_explanation` visible | `apps/web/src/components/journey/FloorSetupComponents.tsx` |
| Resolución URL | `assetUrl()` en `apps/web/src/lib/assetUrl.ts` | — |
| Mensaje N < 10 | **No implementado** | — |
| Filtro solo exactos | **No implementado** | — |

### Ejemplo reproducible del bug funcional

**Input:** `dormitorios=1, banos=1, cocina=1, living_comedor=1, lavadero=0, cochera=0, oficina_escritorio=0`

**Output actual (incorrecto según nuevo contrato):**

- 2 exactos numéricos: `res-1bed-1bath-001`, `res-1bed-1bath-studio-001` (`Monoambiente`)
- 8 parciales con texto `Difiere en...`

**Output esperado:**

- Solo los exactos (hoy: 2)
- Mensaje: catálogo limitado
- Cero cards parciales

### Cambio respecto al spec original

Revocar en `BA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` y `UX_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md`:

- “If there are not 10 exact matches, return the closest examples ranked by match quality.”
- “If exact matches are fewer than 10, closest matches fill the remaining slots.”

Nuevo contrato: **exactos únicamente; mostrar disponibles + aviso si N < 10.**

## Functional Requirements

### RF-1 — Criterio de búsqueda

La búsqueda debe evaluar los 7 campos del MVP:

- `dormitorios`
- `banos`
- `cocina`
- `living_comedor`
- `lavadero`
- `cochera`
- `oficina_escritorio`

Un template califica solo si **todos** los valores coinciden con los ingresados por el usuario.

### RF-2 — Resultados solo exactos

Ningún template con `weighted_distance > 0` debe incluirse en la respuesta de búsqueda.

### RF-3 — Cantidad de resultados

- Si hay `N` exactos con `1 ≤ N ≤ 10`: devolver `N` candidatos distintos.
- Si `N = 0`: respuesta vacía (`candidates: []`).
- **Prohibido** completar con templates cercanos para llegar a 10.

### RF-4 — Mensaje cuando N < 10

Cuando `0 < N < 10`, la UI debe mostrar una nota no bloqueante, por ejemplo:

> Encontramos N ejemplos con esos ambientes. Por ahora no hay más opciones en el catálogo.

La selección de un ejemplo no debe bloquearse.

### RF-5 — Empty state cuando N = 0

Mensaje existente a mantener o refinar:

> No encontramos ejemplos con esos ambientes. Ajusta los numeros y volve a buscar.

Debe exponerse con `role="status"` para accesibilidad.

### RF-6 — Presentación visual por imagen

Cada card de resultado debe mostrar:

- Preview image del plano (`preview_url` → endpoint de catálogo).
- CTA `Usar este ejemplo`.
- `alt` de la imagen con el `label` del template.

No debe mostrarse como contenido principal:

- Título textual del template.
- `match_explanation` (“Coincidencia exacta…”, “Difiere en…”).

### RF-7 — Preview obligatorio en catálogo activo

Todo template activo en el catálogo seed debe tener:

- `preview_image` en `catalog.json`
- Archivo PNG correspondiente en `previews/`
- `preview_url` resoluble en la respuesta de búsqueda

Si falta preview, mostrar placeholder visual (ya implementado) y registrar gap de catálogo.

### RF-8 — Tipología semántica del catálogo

`Monoambiente` no debe aparecer en búsquedas de “1 dormitorio” salvo decisión explícita de producto. Opciones técnicas a evaluar en TA:

- Reclasificar `environment_counts` del studio (ej. `dormitorios: 0`).
- Agregar campo de tipología (`layout_type`: `studio` | `apartment` | …) excluido del match numérico pero usable para filtrado/label.
- Renombrar o retirar el template hasta tener taxonomía clara.

### RF-9 — Selección sin cambios de flujo

`Usar este ejemplo` sigue llamando a `POST /projects/{id}/floors/{floor_id}/template-floorplan` y el piso entra al flujo de validación existente.

### RF-10 — Determinismo

Misma combinación de conteos + mismo catálogo activo → mismos resultados en el mismo orden. Criterio de desempate sugerido: `template_id` ascendente.

## Non-Functional Requirements

- Latencia de búsqueda: < 500 ms p95 con catálogo actual (< 100 templates).
- Endpoint preview: cacheable; `Content-Type: image/png`.
- Sin llamadas runtime a catálogos externos.
- Tests automatizados actualizados en API y web.

## Acceptance Criteria

1. Con `1/1/1/1/0/0/0`, la API devuelve solo templates con esos conteos; **cero** entradas con `match_quality != "exact"` o `weighted_distance > 0`.
2. Con el catálogo actual, esa búsqueda devuelve **2** resultados (hasta corregir monoambiente y/o ampliar catálogo).
3. La UI no muestra texto `Difiere en...` en la grilla de resultados.
4. Cada card con `preview_url` válido muestra la imagen del plano.
5. Con `0 < N < 10`, aparece el mensaje de catálogo limitado.
6. Con `N = 0`, aparece empty state y no hay cards.
7. `GET /api/catalog/floorplan-templates/{template_id}/preview` devuelve PNG para templates activos con preview.
8. Tests `test_template_floorplans.py` y tests de `FloorSetupComponents` / `FloorSetupStep` reflejan el nuevo contrato.
9. Tras corregir `Monoambiente`, no aparece en búsqueda de 1 dormitorio si producto confirma la reclasificación.

## Success Metrics

| Métrica | Objetivo |
|---------|----------|
| `% búsquedas con ≥1 exacto donde el usuario selecciona ejemplo` | Subir vs. baseline actual |
| `template_search_zero_results` | Monitorear combinaciones sin stock para priorizar catálogo |
| `template_search_selected` con match exacto | 100% post-cambio |
| `template_preview_load_error` | < 1% en producción |

## Risks And Assumptions

| ID | Tipo | Descripción |
|----|------|-------------|
| R-1 | Riesgo | Catálogo de 12 templates dejará muchas combinaciones con 0–2 resultados hasta ampliación de contenido |
| R-2 | Riesgo | `Monoambiente` con mismos conteos que 1-dorm genera confusión de producto aunque el match numérico sea “correcto” |
| R-3 | Riesgo | Tests existentes asumen “hasta 10 candidatos con relleno” (`test_search_returns_up_to_ten_candidates`) — deben reescribirse |
| A-1 | Supuesto | `0` = ausencia obligatoria del ambiente |
| A-2 | Supuesto | La búsqueda no filtra por piso; solo define en qué piso se guarda el ejemplo elegido |
| A-3 | Supuesto | No habrá flujo “ver parecidos” en este slice |

## Open Questions For Technical Analysis

Estas preguntas deben resolverse en el documento TA; no quedan bloqueantes de producto salvo R-2:

1. **Matcher:** ¿filtrar en `rank_templates` (`distance == 0`) o nuevo método `filter_exact_templates`? ¿Mantener `rank_templates` para un posible endpoint futuro de similares?
2. **API response:** ¿Eliminar `match_explanation` del payload o mantenerlo para analytics/debug aunque la UI no lo muestre?
3. **Catálogo:** ¿Estrategia mínima para ampliar variantes 1/1/1/1 — duplicar geometrías con IDs distintos o pipeline de generación asistida offline?
4. **Monoambiente:** ¿`dormitorios: 0` o campo `layout_type`? Impacto en seed, matcher, labels y QA.
5. **Preview auth:** El endpoint de preview es público bajo `/api/catalog/...`. ¿Suficiente para producción o requiere token/proyecto?
6. **Docs/tests:** Lista exacta de archivos de QA y e2e a actualizar (`multifloor-template.spec.ts`, `QA_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md`).

## Suggested Implementation Surfaces

Referencia para el analista técnico; no es diseño final.

### Backend

- `apps/api/app/services/floorplan_template_matcher.py` — filtro exacto
- `apps/api/app/services/floorplan_template_import_service.py` — método `search` si se separa responsabilidad
- `apps/api/app/routers/template_floorplans.py` — contrato de respuesta
- `apps/api/app/catalog/floorplan_templates/catalog.json` — ampliación y corrección de metadata
- `apps/api/tests/test_template_floorplans.py` — nuevos casos exact-only

### Frontend

- `apps/web/src/components/journey/FloorSetupComponents.tsx` — mensaje N < 10
- `apps/web/src/components/journey/FloorSetupStep.tsx` — propagar estado si hace falta
- `apps/web/src/components/journey/Journey.module.css` — estilos de grilla/previews
- `apps/web/src/lib/assetUrl.ts` — ya implementado

### Documentation

- Actualizar secciones de búsqueda en `BA_FLOORPLAN_*`, `UX_FLOORPLAN_*`, `QA_FLOORPLAN_*`
- Crear `docs/TA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md` como salida del análisis técnico

## Handoff

Este documento está listo para `technical-analyst`.

Entregable esperado del TA:

- Decisiones sobre matcher, contrato API y tratamiento de `Monoambiente`
- Plan de ampliación mínima del catálogo
- Lista de archivos a modificar con estimación de esfuerzo
- Casos de prueba concretos para QA
