# UX: Floorplan source flow redesign

Date: 2026-06-30

Status: **ready for implementation**

Source: `docs/BA_FLOORPLAN_SOURCE_FLOW_REDESIGN.md`

---

## User flow

### Phase A — Floor count (always first)

```
Enter upload step
  → "How many floors does your home have?" [1] [2] [3]
  → Continue (persists floors)
```

- Default selection: **1** (not 2 — fix `FloorSetupStep` default `floorCount` bug).
- Continue disabled while saving.
- No method tabs visible yet.

### Phase B — Method (segmented, 3 peers)

```
  → "How do you want to add your floorplans?"
  → [Upload file or photo] [Draw from scratch] [Floor plan catalog]
```

Subtitle (EN):

> Upload a file for each floor, draw each floor, or pick matching plans from our catalog.

- All three use `.segmented` / `.segmentedActive` — **no** secondary button in `.actions`.
- Selecting method calls `setGlobalFloorSource` once; shows Phase C.

### Phase C — Per-floor configuration

**Floor switcher** (`FloorReviewSwitcher`) visible when N > 1 for upload and draw.

**Catalog exception:** N > 1 uses **count tabs inside the catalog form**, not separate searches per floor switcher. Floor switcher hidden during catalog count entry OR switcher drives which count tab is active (pick one pattern — **recommended: catalog form owns floor tabs; hide global switcher until results**).

#### Upload (N ≥ 1)

- Active floor label: "File for {floor label}"
- Choose file → Save → status chip on tab (pending / ready)
- User may complete floors in any order.

#### Draw (N ≥ 1)

- Canvas preset (global default OK)
- "Prepare canvas" per active floor
- Tab shows ready when `source_configured`

#### Floor plan catalog

**N = 1**

- 8 count inputs (existing `templateCounts` grid)
- CTA: **Search** (not "Generate")
- Results: up to 10 cards in `templateResults` grid

**N = 2 or 3**

- **Floor tabs** above count grid: Ground floor | Floor 1 | Floor 2
- Each tab: same 8 fields
- **One** CTA at bottom: **Search** (validates all tabs filled)
- User cannot search until every floor tab has been visited OR all fields have defaults — **require explicit review**: enable Search when all 8×N fields are valid numbers (defaults OK).

**Results**

- Same `templateResults` grid as single-floor (≤10 cards)
- Each card:
  - **Preview grid** inside `templatePreviewFrame` when `sample_floor_count > 1`
  - Layout: 2 columns for 2 floors; 3 columns (or 2+1) for 3 floors
  - Each cell: thumbnail + label ("Ground floor", "Floor 1", …)
  - Single CTA: **Use this plan** (configures all floors)

**Partial catalog message** (unchanged semantics):

> We found {n} plans for this combination. The catalog has limited options for this profile.

**Empty state:**

> We couldn't find a {N}-floor home matching those room counts. Try adjusting the numbers or upload your own plans.

Footer: CC BY-NC license note (muted, one line).

---

## State inventory

| State | UI |
|-------|-----|
| `floor_count_pending` | Phase A only |
| `method_pending` | Phase B (floors exist, no `global_source_type`) |
| `configuring_upload` | File picker per floor |
| `configuring_draw` | Canvas preset + prepare |
| `catalog_idle` | Count form visible |
| `catalog_searching` | Search disabled, "Searching..." |
| `catalog_results` | Grid of cards |
| `catalog_selecting` | Use this plan → "Processing..." |
| `all_floors_ready` | Batch CTA (N>1) or auto-advance (N=1) |

---

## Component changes

| File | Action |
|------|--------|
| `PlanJourney.tsx` | Remove `extendedSetup`; delegate to unified step |
| `FloorSetupStep.tsx` | 3-phase wizard; 3-tab segmented; EN copy; default floorCount=1 |
| `GeneratedFloorplanForm.tsx` | Rename display copy to catalog; floor tabs for N>1; single Search; preview sub-grid |
| `Journey.module.css` | Add `.catalogPreviewGrid` for per-floor thumbnails inside card |
| `FloorSetupComponents.tsx` | Reuse `FloorReviewSwitcher`; optional status labels |

### New CSS (suggested)

```css
.catalogPreviewGrid {
  display: grid;
  gap: 4px;
  width: 100%;
  height: 100%;
  padding: 6px;
}
.catalogPreviewGrid[data-floors="2"] {
  grid-template-columns: 1fr 1fr;
}
.catalogPreviewGrid[data-floors="3"] {
  grid-template-columns: repeat(3, 1fr);
}
.catalogPreviewCell {
  display: grid;
  gap: 2px;
  min-width: 0;
}
.catalogPreviewCell img {
  width: 100%;
  aspect-ratio: 4/3;
  object-fit: contain;
  background: #fff;
}
.catalogPreviewLabel {
  font-size: 10px;
  text-align: center;
  color: var(--ops-graphite);
}
```

---

## Copy matrix

| Key | EN | ES |
|-----|----|----|
| Phase A title | How many floors does your home have? | ¿Cuántas plantas tiene la vivienda? |
| Phase B title | How do you want to add your floorplans? | ¿Cómo querés cargar los planos? |
| Tab upload | Upload file or photo | Subir archivo |
| Tab draw | Draw from scratch | Dibujar |
| Tab catalog | **Floor plan catalog** | **Catálogo de planos** |
| Catalog search | Search | Buscar planos |
| Catalog searching | Searching... | Buscando planos... |
| Use plan | Use this plan | Usar este plano |
| License | Plans from CubiCasa5K (CC BY-NC 4.0). | Planos del dataset CubiCasa5K (CC BY-NC 4.0). |

**Remove:** "Multiple floors or examples", "Generar plano", "Generate".

---

## Accessibility

- Phase A floor count: `role="radiogroup"` + `aria-label="Number of floors"`.
- Phase B method: existing `tablist` pattern; third tab **Floor plan catalog**.
- Catalog floor tabs: `role="tablist"` / `role="tab"` / `aria-selected`.
- Preview grid: each img `alt="Candidate {rank}, {floor label}, exact match"`.
- Search results: `role="status"` on coverage / empty messages.
- Keyboard: floor tabs and method segmented reachable via Tab; Enter activates.

---

## Responsive

| Breakpoint | Behavior |
|------------|----------|
| Mobile | Method segmented wraps (`flex-wrap` already); catalog preview grid stacks 1 col if needed |
| ≥820px | `templateResults` 2 columns (existing) |
| Catalog preview grid inside card | 2-up / 3-up per BA; on narrow cards shrink to 1 column |

---

## What not to do

- No carousel for multi-floor previews.
- No composite stitched image.
- No separate Search button per floor.
- No black standalone CTA for catalog/multi-floor.
- Do not show upload file picker before floor count confirmed.

---

## Validation

- Visual: 3 method tabs identical styling in browser.
- `FloorSetupStep.test.tsx`: Phase order, "Floor plan catalog" label, catalog Search with floor tabs mock.
- Manual 2-floor catalog: grid shows 2 labeled thumbnails per card.
- axe / keyboard spot-check on segmented + tabs.

---

## Handoff

```text
frontend-ux-engineer + implementation-engineer

Implement UX per this doc atop TA backend contract.
Start with Phase A/B unified shell, then catalog form floor tabs + catalogPreviewGrid.
```
