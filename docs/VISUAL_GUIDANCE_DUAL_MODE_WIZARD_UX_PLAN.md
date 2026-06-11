# UX/Design Plan: Visual Guidance For The Dual-Mode Wizard

Date: 2026-06-09

Source requirements: `VG-004`, `VG-005`, and `VG-006` from `docs/WIZARD_DUAL_MODE_FUNCTIONAL_SPEC.md`.

## Scope

This plan applies only to the current Next.js wizard in `apps/web`.

It does not cover the legacy Streamlit wizard.

V1 visual guidance uses:

- In-product animations as the preferred format.
- GIF loops only where a compact loop is cheaper and clearer than a coded animation.
- Static annotated fallbacks for every animated visual.

MP4 and WebM are out of scope for V1.

The product decision for GIF behavior is locked: GIFs are simple loops, without pause or restart controls. To satisfy VG-006, GIFs must not start moving on first step render. They load/play only after the user explicitly opens the visual help, and the user can stop the motion by closing/collapsing the help or returning to the static fallback.

No open product questions remain in this document.

## UX And Visual Direction

The wizard should feel like a calm guided plan assistant, not like a video tutorial library. Visual guidance should sit inside the existing Next.js visual language: paper-like panels, technical-plan grid, compact borders, restrained blue accents, clear overlays, and operational precision.

For `self_serve`, visual guidance reduces uncertainty. The user should see a static visual cue near the task before deciding what to do, with motion available on demand.

For `assisted_sales`, visual guidance is a utility. It stays collapsed by default and opens from an explicit help control in the step header or local tool area. Seller mode should not spend screen real estate on explanatory visuals unless the salesperson asks for them or hits a blocker.

Design principles:

- Put visual help beside the decision, not in a separate education page.
- Keep the primary CTA visible and usable while assets load.
- Use annotated overlays, cursor paths, highlight pulses, split comparisons, and step-by-step reveals.
- Avoid decorative animation. Every animation must explain a concrete action, quality signal, or decision.
- Use the same content model for Spanish and English.

## Placement Model

Introduce a shared visual guidance pattern for the wizard:

- `VisualGuidanceCard`: inline self-serve card with poster, caption, and "Ver ejemplo" / "View example".
- `VisualGuidanceDrawer`: collapsed seller help panel opened from a small help button in the step header.
- `VisualGuidanceCallout`: contextual help shown near validation errors or blockers.
- `MotionPlayer`: controller for in-product animations with play, pause, replay, reduced-motion handling, and static fallback.
- `GifLoopPanel`: explicit-open GIF panel with a loop and a close/collapse control, but no pause/restart UI.

Default by mode:

| Mode | Default state | Placement | Density |
| --- | --- | --- | --- |
| `self_serve` | Static poster visible; motion starts only after user action | Right-side or top inline guidance card, depending viewport | High guidance, plain language |
| `assisted_sales` | Collapsed | Help button in step header or compact drawer | Low guidance, checklist-style |

On mobile, visual guidance appears below the step intro and above the primary workspace only when opened. It must not push the primary CTA out of reach after loading.

## Flow Inventory

| Flow moment | User risk | Placement | Recommended format | Control behavior |
| --- | --- | --- | --- | --- |
| Wizard start / qualification | User does not understand what the wizard will ask for or how long it takes. | Self-serve: inline card in qualification intro. Assisted: no default visual. | In-product 3-step path animation using the wizard's own visual language. | Starts from poster. Play/pause/replay for coded animation. Static fallback lists the journey. |
| Upload: what floorplan to use | User uploads a photo, cropped file, or unclear plan. | Upload step, next to the file picker. | In-product comparison animation: good plan vs blurry/cropped/low-contrast examples. | Starts from poster. Play/pause/replay. Reduced motion shows annotated static examples. |
| Upload: low-quality or failed processing | User needs recovery after rejection or planner failure. | Error recovery callout near the upload/retry controls. | Static annotated examples first; optional GIF loop showing "replace file -> upload again". | GIF loads only after "Ver ejemplo". Loop has close/collapse control. |
| Processing | User may think the system is stuck. | Processing/status panel. | Lightweight in-product progress animation showing parse, detect, review prep. | Short coded loop can run only while processing, respects `prefers-reduced-motion`, and stops when processing ends. |
| Plan validation: compare original vs detected | User does not know what "correct" looks like. | Review workspace, near the original/detected split. | In-product split overlay animation with walls, doors, windows, and inside/outside colors appearing in sequence. | Starts from poster in self-serve; collapsed in seller. Play/pause/replay. |
| Plan validation: correction tools | User does not know how paint/line/area editing changes cells. | Help drawer tied to the editor toolbar. | In-product cursor-path animation for single cell, line, and area examples. | Manual play. Pausable. Keyboard accessible. |
| Room naming | User does not know whether names should be generic, duplicated, or customer-friendly. | Room naming step, above the room list and beside the matrix highlight. | In-product animation: select room -> highlighted region -> type customer-facing name -> duplicate blocked. | Starts from poster. Play/pause/replay. Static fallback includes naming examples. |
| Main entry | User may choose an interior door or secondary entrance. | Main-entry marker step, beside the matrix. | In-product marker animation: highlight exterior-adjacent door and click marker. | Starts from poster. Play/pause/replay. |
| Alarm panel location | User may confuse alarm panel with electric board or ignore router/electric criteria. | Alarm-panel-location step, above criteria confirmation and beside the matrix. | In-product room-based feasibility animation: choose room, show router/electric criterion, confirm electric availability. | Starts from poster. Play/pause/replay. Static fallback shows acceptable vs not acceptable examples. |
| Risk overlay | User does not understand color meaning or why risk affects kit. | Risk step, next to legend and risk summary. | In-product legend reveal: low/medium/high zones appear over a simplified plan. | Starts from poster. Play/pause/replay. Color labels always visible. |
| Proposal device placement | User does not understand why devices appear on specific doors/windows/rooms. | Proposal step, near proposal overlay and package cards. | In-product sequential reveal: entry protection, perimeter sensors, motion sensors, sirens/keypad. | Starts from poster. Play/pause/replay. |
| Final price and next steps | User may not understand installation inclusion, line items, or what happens after payment/link. | Price step, near line items and CTA. | In-product micro-animation expanding total into devices, installation, and next step. | Starts from poster. Play/pause/replay. Static fallback is a labeled price anatomy image. |

## Format Guidance

Use in-product animations when the visual explains UI interaction, state change, or decision logic:

- Plan comparison.
- Matrix correction.
- Room naming.
- Marker placement.
- Alarm panel feasibility.
- Risk and proposal overlays.
- Price anatomy.

Use GIF loops only for short, self-contained examples that do not need precise user control:

- Retry/replace upload after low-quality file.
- Optional "what happens next" loop in self-serve confirmation, if needed later.

Do not use GIFs for long explanations, high-density text, color-only legends, or anything requiring pause at a specific frame.

## Motion Control Rules

All motion must comply with VG-006.

In-product animations:

- Render a static poster first.
- Start only after the user activates play, except low-motion processing status while work is actively running.
- Provide play, pause, and replay controls.
- Preserve focus when opened inside a drawer or card.
- Stop when the user leaves the step.
- Respect `prefers-reduced-motion: reduce` by showing static fallback and hiding motion controls that would not function.

GIF loop panels:

- Do not set the animated GIF as the initial visible asset on step render.
- Show a static poster first.
- Load the GIF only after explicit user action.
- Loop continuously once opened.
- Do not show pause or restart controls.
- Provide "Cerrar ejemplo" / "Close example" or collapse behavior that returns to the static poster and removes or hides the animated GIF.
- In reduced-motion mode, never load the GIF; show the static fallback.

Autoplay is allowed only for non-essential, low-motion system status while processing is in progress. It must stop automatically when the state changes and must degrade to static progress text for reduced-motion users.

## Asset Loading And Optimization

Primary form interactions and CTAs must never wait for visual guidance assets.

Recommended implementation approach:

- Add a visual guidance manifest keyed by `step`, `entry_context`, `locale`, and `asset_id`.
- Store static posters and GIFs under `apps/web/public/visual-guidance/`.
- Keep in-product animations as code-split React/CSS/SVG components loaded only when the visual guidance card or drawer becomes visible.
- Use static posters as the first render for self-serve help.
- Use `loading="lazy"` and low fetch priority for poster images that are below the fold.
- Do not assign GIF `src` until the user opens the loop panel.
- Preload the next step's poster only after the current step is ready and the browser is idle.
- Cache assets with immutable filenames or a content hash once production hosting supports it.
- Track actual asset file weight in the manifest.

Soft performance targets for V1:

| Asset type | Target | Escalation threshold |
| --- | --- | --- |
| Static poster | Under 80 KB when practical | Review if over 150 KB |
| In-product animation component | Under 25 KB gzip per lazy chunk when practical | Review if over 50 KB gzip |
| GIF loop | Under 900 KB when practical | Review if over 1.5 MB |
| Total initially loaded visual guidance per step | Poster only | No animated asset on initial render |

These are engineering targets, not hard business limits. If a visual exceeds the threshold, it needs an explicit reason and a lighter fallback.

GIF production constraints:

- Keep dimensions close to rendered size.
- Use limited palettes.
- Keep frame count short.
- Avoid embedded text where localization would create duplicate heavy assets.
- Prefer overlay captions in HTML so ES/EN localization does not duplicate the animation.

## Accessibility Requirements

Every visual guidance item must include:

- Localized purpose text.
- Localized alt text for the poster.
- Static fallback.
- Text summary adjacent to the visual, not hidden inside the image.
- Keyboard access for open, close, play, pause, and replay where those controls exist.
- Visible focus state.
- No flashing above safe thresholds.
- No meaning conveyed by color alone.
- Labels or patterns for risk colors and plan cell types.
- Screen-reader-friendly status when an animation opens, pauses, resumes, closes, or is replaced by reduced-motion fallback.

Reduced-motion behavior:

- In-product animations show static fallback by default.
- GIF loops do not load.
- Processing status uses text/progress state instead of continuous motion.

Localization:

- Captions, alt text, control labels, and fallback summaries must exist in Spanish and English.
- Do not bake localized instructional text into GIF frames unless the duplicated file weight is accepted deliberately.

## Analytics

Use the functional spec's proposed events:

- `wizard_help_opened`
- `wizard_visual_asset_viewed`

Recommended event properties:

- `entry_context`
- `project_id`
- `step`
- `asset_id`
- `asset_kind`: `in_product_animation`, `gif_loop`, `static_fallback`
- `locale`
- `opened_from`: `inline_card`, `drawer`, `error_callout`
- `reduced_motion`: boolean
- `asset_loaded`: boolean
- `asset_load_ms`
- `asset_load_failed`: boolean

Event failures must not block wizard actions.

## Implementation Slices

1. Create the visual guidance content model and shared components.

   Include `VisualGuidanceCard`, `VisualGuidanceDrawer`, `MotionPlayer`, `GifLoopPanel`, manifest metadata, reduced-motion handling, and analytics hooks.

2. Implement the highest-risk self-serve guidance first.

   Prioritize upload quality, plan validation, room naming, main entry, and alarm panel location.

3. Add risk, proposal, and price guidance.

   These moments support trust and conversion, but they depend less on direct manipulation.

4. Add assisted-sales collapsed help.

   Reuse the same manifest, render compact summaries, and keep assets behind the step-level help control.

5. Add performance and accessibility QA.

   Test lazy loading, no initial GIF motion, reduced motion, keyboard operation, alt text, and analytics payloads.

## Acceptance Criteria

Functional:

- Every VG-001 moment has a mapped visual guidance item in the Next.js wizard.
- `self_serve` shows a static visual guidance entry point for each major confusing step.
- `assisted_sales` keeps visual guidance collapsed by default.
- No MP4 or WebM asset is required or referenced for V1 visual guidance.
- GIFs are used only as explicit-open loops and never as initial autoplay content.
- In-product animations are preferred for interaction-heavy guidance.

Motion and control:

- In-product animations start from a static poster and expose play, pause, and replay.
- GIF loops expose no pause or restart controls.
- GIF loops can be stopped by closing or collapsing the panel, returning to the static fallback.
- Leaving a step stops any active in-product animation and hides active GIF loop panels.
- `prefers-reduced-motion: reduce` shows static fallback and prevents GIF loading.

Performance:

- Primary CTA and form controls render and remain usable before visual assets load.
- Animated GIF `src` is not set until the user opens the GIF loop panel.
- In-product animation code is lazy-loaded outside the critical step render path.
- Asset load failures show the static fallback and do not block step completion.
- The manifest records file weight for every static and GIF asset.

Accessibility:

- Each visual guidance item has localized alt text, purpose, caption, and static fallback.
- Motion controls are keyboard accessible and have visible focus states.
- Color-coded plan/risk visuals include text labels or non-color indicators.
- Screen readers receive useful labels for open, close, play, pause, replay, and reduced-motion fallback states.

Mode-specific UX:

- Self-serve visual copy uses plain language and explains why the step matters.
- Seller visual copy is compact, operational, and avoids repeated onboarding language.
- Seller help can be opened without changing step state or losing unsaved inputs.

Analytics:

- Opening help emits `wizard_help_opened`.
- Viewing/loading a visual emits `wizard_visual_asset_viewed`.
- Events include `entry_context`, `step`, `asset_id`, `asset_kind`, and `locale`.
- Analytics failures never block wizard actions.

QA:

- Component tests cover default collapsed seller help, visible self-serve posters, reduced-motion fallback, and GIF lazy loading.
- Playwright coverage verifies that an initial step render does not start GIF motion or block the primary CTA.
- Visual review verifies desktop and mobile layouts for every guidance placement.
- Accessibility review verifies keyboard operation, focus order, contrast, alt text, and reduced-motion behavior.
