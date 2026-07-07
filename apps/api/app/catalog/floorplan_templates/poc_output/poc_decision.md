# PoC decision — realistic floorplan catalog

Date: 2026-06-30

## Winner (customer-facing)

**Primary:** `module` for covered typologies (studio, 1-bed basic, 2-bed basic).  
**Fill:** `graph_first` for all other exact-match profiles.  
**Optional:** `resplan` when `ResPlan.zip` is present and yields valid exact matches.  
**Excluded:** `box_legacy` — validation-only baseline, not shipped in `realistic-v1` catalog.

## Evidence

- `poc_review_report.json`: 12 representative profiles; customer-facing recommendation `module`.
- Full tiered build (`generation_report.json`): 3600 templates, 0 shortfalls, approaches `module` (120) + `graph_first` (3480), no `box_legacy`.
- Visual acceptance: `visual_quality.py` checklist AC-V1–AC-V8; tier-1 profiles (176) require visual pass.

## Rationale

| Approach | Realism | Coverage | Verdict |
|----------|---------|----------|---------|
| box_legacy | Low | High | Reject for UX |
| module | High (covered types) | Narrow | Ship where defined |
| graph_first | Medium–high | Broad | Default fill |
| resplan | High | Dataset-limited | Adapt when available |

## Next operations

- Catalog on disk: `apps/api/app/catalog/floorplan_templates/` (`generator_version=realistic-v1`).
- BA contract: `docs/BA_REALISTIC_FLOORPLAN_CATALOG.md`.
- Re-import DB: `POST /api/projects/{id}/template-floorplans/seed` or app auto-seed on search.
