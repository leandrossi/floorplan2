# Business Analyst Handoff: Catálogo Realista de Planos (Tiered)

Date: 2026-06-30

Status: approved for implementation (supersedes visual bar in `BA_PROCEDURAL_FLOORPLAN_CATALOG.md` for customer-facing quality)

Related:

- `docs/BA_PROCEDURAL_FLOORPLAN_CATALOG.md` — cobertura exacta, import DB, búsqueda (sigue vigente).
- `docs/TA_PROCEDURAL_FLOORPLAN_CATALOG.md` — infra técnica de catálogo offline.
- `apps/api/app/catalog/floorplan_templates/poc_output/poc_review_report.json` — decisión PoC.
- `apps/api/app/catalog/floorplan_templates/visual_quality.py` — checklist automático.

## Problem Statement

El catálogo procedural rectangular cumple validación de matriz pero **no es presentable como plano residencial creíble**: habitaciones con formas uniformes, conectividad pobre, percepción de “cajas”. El usuario necesita ejemplos que se parezcan a una vivienda real para elegir y avanzar a Plan check.

## Product Decision

| Tema | Decisión |
|------|----------|
| Calidad visual | **Residencial creíble** obligatorio para catálogo activo customer-facing |
| Fuentes | Híbrido tiered: **módulos** + **graph-first** + **ResPlan** cuando hay match válido |
| Legacy box partitioner | Solo diagnóstico/PoC; **no** entra al catálogo activo |
| Cobertura | **Tiered**: tier-1 (~176 perfiles) con 5 variantes creíbles; long-tail con gap reportado |
| Búsqueda | Exact match por DB sin cambios de contrato (5 resultados, `variant_index`) |
| Sin ejemplos creíbles | UI honesta: informar cobertura parcial o ausencia; no rellenar con cajas |

## Visual Acceptance Criteria (AC-V)

| ID | Criterio | Verificación |
|----|----------|--------------|
| AC-V1 | ≥2 aspect ratios distintos entre ambientes del mismo plano | `visual_quality.distinct_aspect_ratios` |
| AC-V2 | ≥2 puertas interiores | `door_count` |
| AC-V3 | ≥1 ventana en fachada | `window_count` |
| AC-V4 | Puerta principal tocando exterior | `main_entry_exterior` |
| AC-V5 | ≥1 puerta en pared compartida entre ambientes | `shared_wall_doors` |
| AC-V6 | Variación de tamaños entre ambientes (no todas iguales) | `room_area_uniformity < 0.85` |
| AC-V7 | Ventana en ambiente principal cuando hay perímetro exterior | `main_room_windows` |
| AC-V8 | Sin `blocking_errors` al materializar | `ReviewPlanner.validate()` |

Tier-1: deben pasar AC-V1–AC-V8.  
Long-tail: AC-V8 obligatorio; AC-V1–AC-V7 deseables; si no hay 5 creíbles, reportar gap.

## Tier Definition

**Tier-1** (prioridad de catálogo):

- `dormitorios` 0–3
- `banos` 1–2
- `living_comedor` = 1
- `cocina` 0–1
- suma(`lavadero`,`cochera`,`oficina_escritorio`,`otros`) ≤ 2
- `otros` ≤ 1

≈176 perfiles de 720.

**Long-tail**: resto. Puede quedar sin 5 ejemplos; `generation_report.json` lista `long_tail_gaps`.

## PoC Outcome (12 perfiles)

Enfoque recomendado para customer-facing: **`module`** donde hay tipología predefinida; **`graph_first`** como fill general; **`resplan`** si hay dataset local y match exacto válido.

Artefacto: `poc_output/poc_review_report.json`.

## Functional Requirements (delta)

### RF-R1 — Generación tiered offline

CLI: `generate_tiered_catalog.py` con `generator_version=realistic-v1`.

### RF-R2 — Metadata de calidad

Payload incluye `layout_approach`, `visual_quality_score`, `generator_version`.

### RF-R3 — Reporte de huecos

`generation_report.json` con `profiles_with_shortfall` y `long_tail_gaps`.

### RF-R4 — API de cobertura

Search response expone `variants_expected`, `variants_returned`, `coverage_status`.

### RF-R5 — UI honesta

Mensajes distintos para: 5 ejemplos, cobertura parcial, sin ejemplos creíbles.

## Out of Scope

- Realismo fotorrealista o medidas comerciales exactas.
- 720×5 con calidad box-legacy.
- Generación en runtime por búsqueda.

## Success Metrics

- 100% tier-1 con 5 templates activos que pasan AC-V1–AC-V8.
- 0 templates activos customer-facing con `layout_approach=box_legacy`.
- Long-tail gaps documentados en reporte (no ocultos).
- PoC reproducible: `run_layout_poc.py`.
