# UX: Corrección de Búsqueda de Ejemplos de Planos

Date: 2026-06-29

Status: ready for implementation

Source:

- `docs/BA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md`
- `docs/TA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md`

Supersedes (search contract only):

- `docs/UX_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md` § Template Floorplan Selector, § Template Selection acceptance criteria, y cualquier referencia a “10 candidatos con relleno por similitud”.

---

## Resumen de visión

El usuario define **cuántos ambientes tiene su vivienda** y espera ver **solo planos que cumplan exactamente ese perfil**, presentados como **imágenes comparables** para elegir distribución. La búsqueda deja de ser un ranking de similitud; pasa a ser un **filtro estricto + galería visual**.

La confianza del flujo depende de tres cosas visibles:

1. **Cero ruido** — no aparecen cards con “Difiere en…”.
2. **El plano es el contenido** — la preview ocupa la card; el nombre queda en `alt`, no como título.
3. **Honestidad de catálogo** — si hay pocos exactos, un aviso breve; si hay cero, guía para ajustar cantidades.

El resto del journey (multi-piso, validación, propuesta) **no cambia**. Solo se corrige el contrato de búsqueda y se alinea la presentación con la estética ops del wizard.

---

## Principios UX (heredados + específicos)

Heredados del wizard (`UX_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md`):

- El plano es el héroe.
- Una acción primaria por pantalla (`Buscar ejemplos` → elegir uno → continuar).
- Lenguaje residencial plano en `self_serve`; controles compactos en `assisted_sales`.
- Rojo reservado para errores bloqueantes; este slice no introduce estados de error nuevos en la grilla.

Específicos de esta corrección:

| Principio | Implicación |
|-----------|-------------|
| Exactitud antes que volumen | Mejor 2 opciones correctas que 10 mezcladas. |
| Comparación visual | El usuario elige por distribución espacial, no por texto de match. |
| Transparencia de stock | Aviso no bloqueante cuando `N < 10`; nunca inventar resultados. |
| Sin ranking visible | No badges “Muy parecido”, no `match_explanation`, no resumen de ambientes en card. |
| Determinismo perceptible | Mismo orden en cada búsqueda (backend: `template_id` ASC). |

---

## Cambio de modelo mental

### Antes (revocado)

```
Ingreso conteos → API devuelve hasta 10 → mezcla exactos + cercanos → card con label + match + explicación
```

### Después (contrato actual)

```
Ingreso conteos → API devuelve solo exactos (0..10) → galería de previews → CTA por card
                      ↓
              N = 0  → empty state
              0 < N < 10 → nota de catálogo limitado
              N ≥ 1 → selección habilitada
```

**Significado de `0` en un campo:** el plano **no debe tener** ese ambiente. No es “no me importa”.

**Monoambiente:** tras corrección de catálogo (`dormitorios: 0`), no aparece en búsquedas de 1 dormitorio. Fuera de scope: CTA “ver parecidos” o hint “¿Monoambiente?”.

---

## Baseline estético — conservar ops, corregir drift

La implementación parcial de previews introdujo estilos que **no coinciden** con el sistema visual del wizard Officina Chiara. La corrección funcional debe **revertir ese drift**, no extenderlo.

### Referencia canónica (conservar)

Tokens y superficies del wizard (`ops-tokens.css`, `Wizard.module.css`, `Journey.module.css`):

| Token / patrón | Valor / uso |
|----------------|-------------|
| `--ops-rule` | Borde principal `rgba(31, 39, 52, 0.16)` |
| `--ops-blue` / `--ops-blue-soft` | Acento y estado activo |
| `--ops-panel`, `#fffdf8` | Fondos de panel y frames de imagen |
| `border-radius` | **2px** en cards, inputs, botones dentro de `.wizardShell` |
| Tipografía | Aptos / DIN en UI; Cascadia Mono en labels técnicos (`.toolLabel`) |
| Controles de selección | `.segmented` + `.segmentedActive` |
| Cards con preview | Patrón `.reviewVisualCard` + `.reviewPlanFrame` o `.uploadGuideImageFrame` |
| Texto secundario | `.muted` (`--ops-muted`) |
| CTA primario/secundario | Componente `Button` (`variant="secondary"` para buscar) |

### Drift a corregir (última implementación)

Estilos actuales en `Journey.module.css` líneas ~2008–2078 que **no deben mantenerse**:

| Elemento | Implementado hoy | Debe pasar a |
|----------|------------------|--------------|
| `.floorSwitcherItem` / `Active` | `border-radius: 10px`, `--accent`, `--border-subtle` | Mismo patrón que `.segmented` / `.segmentedActive` |
| `.templateCard` | `border-radius: 12px`, `--surface-elevated` | `.reviewVisualCard` o variante: `border-radius: 2px`, `#fffdf8`, `var(--ops-rule)` |
| `.templatePreview` | `background: #f4f6f8` | Frame blanco con borde ops, como `.reviewPlanFrame img` |
| `.templateCardActions button` | `<button>` crudo sin `Button` | `Button` `variant="secondary"` o `quiet`, ancho completo |
| Inputs de conteo | `<label>` + `<input>` sin estilo wizard | Grid `.templateCounts` con inputs que hereden `.wizardShell input` (min-height 40px, radius 2px) |

**Regla:** ningún token nuevo (`--accent`, `--border-subtle`, `--surface-elevated`) en este slice. Reutilizar variables ops existentes.

---

## Flujo de usuario

### Entrada

1. Usuario en `FloorSetupStep` elige origen `Elegir ejemplo` (global o por piso activo).
2. Ve formulario de 7 conteos + `Buscar ejemplos`.
3. Opcional: cambia de piso con `FloorReviewSwitcher` (multi-piso); conteos son por sesión de búsqueda del piso activo (sin persistir por piso en MVP).

### Búsqueda

1. Usuario ajusta números (mín. 0).
2. Pulsa `Buscar ejemplos` → loading `Buscando...` en el mismo botón.
3. API devuelve solo exactos.

### Resultados

| Estado | Condición | UI |
|--------|-----------|-----|
| Idle | `!searched` | Solo formulario; sin mensajes de resultado |
| Loading | `loading` | Botón deshabilitado; sin skeleton en grilla (catálogo pequeño) |
| Empty | `searched && N === 0` | Mensaje status (ver copy) |
| Limited catalog | `searched && 0 < N < 10` | Nota status **encima** de la grilla |
| Results | `searched && N ≥ 1` | Grilla de cards imagen + CTA |

### Selección

1. `Usar este ejemplo` → busy global del step → `Preparando...` vía `busy` del padre si aplica.
2. Éxito: piso pasa a `ready_for_review` / `source_configured`; flujo existente hacia validación.
3. Error: mensaje global del wizard (patrón `onError` existente); cards permanecen visibles para reintentar.

---

## Componente: `TemplateFloorplanSelector`

### Estructura DOM (orden de lectura)

```
.templateSelector
├── .templateCounts          (grid 7 campos)
├── Button[Buscar ejemplos]
├── p.muted[role=status]     ← solo si 0 < N < 10 (RF-4)
├── p.muted[role=status]     ← solo si N === 0 (RF-5)
└── .templateResults
    └── article.templateCard × N
        ├── img.templatePreview | .templatePreviewPlaceholder
        └── .templateCardActions
            └── Button[Usar este ejemplo]
```

**Orden a11y:** status de catálogo limitado **antes** de la grilla cuando `0 < N < 10` (TA Phase 3).

### Formulario de conteos

- Campos en orden del MVP: Dormitorios, Baños, Cocina, Living/comedor, Lavadero, Cochera, Oficina/escritorio.
- `type="number"`, `min={0}`.
- Labels visibles (no depender solo de placeholder).
- Grid: `repeat(auto-fit, minmax(140px, 1fr))` — ya implementado; mantener densidad en `assisted_sales`.

### Botón buscar

- `Button variant="secondary"`.
- Estados: `Buscar ejemplos` | `Buscando...` (disabled).

### Card de resultado

**Contenido visible:**

- Preview PNG (`preview_url` vía `assetUrl`).
- CTA `Usar este ejemplo`.

**Contenido oculto / solo a11y:**

- `alt={candidate.label}` en la imagen.
- No renderizar: `label`, `match_explanation`, `match_quality`, resumen de ambientes.

**Preview ausente:**

- Placeholder `.templatePreviewPlaceholder` con estilo ops (borde dashed `--ops-rule-strong`, fondo `#fffdf8`), coherente con `.emptyPreview`.

**Layout grilla:**

| Viewport | Columnas |
|----------|----------|
| Desktop (≥820px) | 2 columnas fijas preferidas (`minmax(280px, 1fr)`) para comparación lado a lado |
| Tablet | `auto-fit, minmax(220px, 1fr)` |
| Mobile | 1 columna; preview `aspect-ratio: 4/3`, `object-fit: contain` |

### Estilos objetivo (CSS)

Alinear `.templateCard` con `.reviewVisualCard`:

```css
/* Objetivo — reemplazar bloque actual ~2049–2078 */
.templateCard {
  background: #fffdf8;
  border: 1px solid var(--ops-rule, var(--border));
  border-radius: 2px;
  display: flex;
  flex-direction: column;
  gap: 0;
  min-width: 0;
  overflow: hidden;
}

.templatePreview {
  aspect-ratio: 4 / 3;
  background: white;
  border-bottom: 1px solid var(--ops-rule, var(--border));
  display: block;
  object-fit: contain;
  width: 100%;
}

.templateCardActions {
  padding: 12px 14px 14px;
}
```

Alinear `.floorSwitcher` con `.segmented`:

```css
/* Objetivo — reemplazar bloque actual ~2008–2030 */
.floorSwitcherItem,
.floorSwitcherActive {
  background: #fffdf8;
  border: 1px solid var(--ops-rule, var(--border));
  border-radius: 2px;
  /* resto: flex column, padding 8px 12px */
}

.floorSwitcherActive {
  background: var(--ops-blue-soft, #e7efff);
  border-color: rgba(24, 88, 216, 0.26);
  box-shadow: none;
  color: var(--ops-blue, #1858d8);
}
```

---

## Copy (español, definitivo)

| Contexto | Texto |
|----------|-------|
| CTA buscar | `Buscar ejemplos` |
| Loading buscar | `Buscando...` |
| Catálogo limitado (RF-4) | `Encontramos {N} ejemplos con esos ambientes. Por ahora no hay más opciones en el catálogo.` |
| Empty state (RF-5) | `No encontramos ejemplos con esos ambientes. Ajusta los numeros y volve a buscar.` |
| CTA card | `Usar este ejemplo` |
| Error búsqueda (global) | `No pudimos buscar ejemplos.` (existente) |
| Error selección (global) | `No pudimos preparar el ejemplo.` (existente) |

**Revocado — no mostrar nunca en UI:**

- `Difiere en…`
- `Coincidencia exacta`
- `Muy parecido` / `Cercano`
- Título textual del template como heading visible

---

## Componente: `FloorReviewSwitcher`

Sin cambio funcional. Solo alineación visual con `.segmented` (ver baseline estético).

Comportamiento existente a mantener:

- `role="tablist"` / `role="tab"` / `aria-selected`.
- Oculto si `floors.length <= 1`.
- Muestra `label` + status del piso.

---

## Estados — inventario completo

| ID | Estado | Trigger | UI |
|----|--------|---------|-----|
| S-01 | Pre-búsqueda | Montaje / cambio de conteos sin buscar | Formulario only |
| S-02 | Buscando | Click buscar | Botón loading |
| S-03 | Sin resultados | API `candidates: []` | Empty status |
| S-04 | Catálogo limitado | `0 < len < 10` | Status + grilla |
| S-05 | Resultados | `len ≥ 1` | Grilla |
| S-06 | Seleccionando | Click CTA | `busy` en step padre |
| S-07 | Preview error | `img` onError (opcional futuro) | Placeholder; no bloquea selección |

No implementar en este slice: skeleton cards, paginación, “ver parecidos”, reorder client-side.

---

## Accesibilidad

| Requisito | Implementación |
|-----------|----------------|
| Empty / limited catalog | `role="status"` en `<p className={styles.muted}>` |
| Imágenes | `alt` descriptivo con `candidate.label`; lazy loading OK |
| Formulario | Labels asociados a cada input numérico |
| Floor switcher | Tablist semantics (ya implementado) |
| Foco tras selección | Mantener comportamiento del step padre; no mover foco dentro de la grilla en este slice |
| Contraste | Texto `.muted` sobre fondo panel cumple ops; CTA vía `Button` |

---

## Responsive

- Conteos: 2–4 columnas según ancho; colapsar a 1 columna &lt;640px (patrón `.formGrid` del wizard).
- Grilla resultados: 2 cols desktop → 1 col mobile.
- CTA full-width en card en todos los breakpoints.
- Sin layout shift: reservar `aspect-ratio: 4/3` en preview y placeholder.

---

## Modos de entrada

| Modo | Diferencia |
|------|------------|
| `self_serve` | Mismos componentes; copy ya es conversacional |
| `assisted_sales` | Misma UI; operador puede escanear grilla densa sin texto de match |

No hay variante visual separada por modo en este slice.

---

## Analytics (sin cambio de eventos)

Mantener eventos existentes; post-cambio `match_quality` será siempre `exact` en resultados visibles:

- `web_template_floorplan_searched` — añadir prop opcional `result_count`.
- `web_template_floorplan_selected` — `match_quality` redundante pero estable.

---

## Criterios de aceptación UX

1. Con `1/1/1/1/0/0/0`, la grilla muestra **solo** previews de exactos; **cero** texto “Difiere”.
2. Ninguna card muestra título ni badge de match como contenido visible.
3. Con `0 < N < 10`, aparece el mensaje de catálogo limitado **arriba** de la grilla, con `role="status"`.
4. Con `N = 0` tras buscar, empty state con `role="status"`; grilla vacía.
5. Cada card con `preview_url` muestra imagen; sin URL, placeholder ops.
6. `Usar este ejemplo` usa componente `Button`, estilo coherente con wizard.
7. Cards y floor switcher usan `border-radius: 2px` y tokens ops — **no** radius 10–12px ni tokens genéricos.
8. Monoambiente no aparece en búsqueda 1 dormitorio tras fix de catálogo (validación manual + API).
9. Flujo multi-piso: cambiar tab de piso no pierde conteos de búsqueda en sesión (comportamiento actual).
10. Regresión visual: `FloorSetupStep` se ve consistente con `segmented`, `.toolSection`, `.reviewVisualCard` del mismo journey.

---

## Superficies de implementación

| Archivo | Cambio UX |
|---------|-----------|
| `FloorSetupComponents.tsx` | Mensaje RF-4; `Button` en card; orden DOM status |
| `Journey.module.css` | Reescribir bloques template/floorSwitcher según baseline ops |
| `FloorSetupStep.test.tsx` | Assert limited-catalog message |
| `FloorSetupComponents.test.tsx` | Assert no match text; assert status placement |

Backend y catálogo: ver TA; sin impacto visual directo salvo más/menos cards.

---

## Fuera de scope UX

- CTA “Ver opciones parecidas”.
- Hint “¿Monoambiente?” que setee `dormitorios=0`.
- Paginación o scroll infinito.
- Zoom/lightbox de preview.
- Título visible del template o leyenda de ambientes en card.
- Re-diseño del formulario de conteos más allá de alinear inputs al wizard.

---

## Handoff

Listo para implementación frontend en el mismo vertical slice que matcher + catálogo (TA Phase 3).

Orden sugerido:

1. Backend exact-only (para probar estados reales).
2. Mensaje RF-4 + tests UI.
3. Corrección estética CSS/components (floor switcher + template cards).
4. QA manual según TA § Manual QA.

Tras merge, actualizar status de este doc a `implemented` y revocar párrafos obsoletos en `UX_FLOORPLAN_EXAMPLES_AND_MULTIFLOOR.md`.
