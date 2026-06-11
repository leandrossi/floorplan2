# Floorplan2 Wizard Motion Style Guidelines

Status: approved after `home-basic-v4.svg`.

These guidelines apply to the first eight customer wizard pop-up animations:

1. Home Basic
2. Floor Plan
3. Plan Check
4. Room Names
5. Main Door
6. Control Panel
7. Diagnosis
8. Recommended Kit

## Approved Direction

- Use a clean architectural UI style, not a playful illustration style.
- Prefer simple, high-quality 2D plan graphics with thick wall lines, precise openings, and quiet grid backgrounds.
- Use generated raster imagery only for the plan/scene base when it gives a better result than hand-drawn SVG.
- Do not use real-world elements such as hands, pencils, desks, rulers, photos, or realistic objects.
- Keep the animation surface inside a dismissible pop-up. The underlying wizard screen remains unchanged.
- The pop-up opens only the first time the user reaches the step. Closing it prevents automatic reopening.
- All visible copy for the current prototype stage is English.

## Visual System

- Canvas: `960 x 540` SVG prototype.
- Layout: left side for the main architectural visual; right side for explanatory step/bullet cards.
- Background: off-white/white with fine gray drafting grid.
- Main line color: near-black.
- Accent colors are allowed only when they clarify the floorplan:
  - windows: muted blue;
  - door swings or doorway accents: muted amber/brown.
- Avoid decorative gradients, purple/blue gradients, dark hero treatments, cartoon shapes, and generic SaaS illustration tropes.

## Floorplan Style

- Floorplans should resemble `simple_plan.jpg` in spirit:
  - four-room or compact apartment layout when a generic example is enough;
  - thick exterior and interior walls;
  - subtle grid inside the rooms;
  - windows as clean straight symbols;
  - doors as technical swing symbols when the step benefits from that clarity;
  - readable room labels only when they support the concept.
- Labels should be SVG text layered over generated imagery when possible, to avoid raster text artifacts.

## Icon System

- Icons should use the provided PNG icon style as reference for Home Basic:
  - `icons/step-upload-floorplan.png`
  - `icons/step-analyze-risks.png`
  - `icons/step-set-up-security.png`
  - `icons/step-ship-home.png`
- Icons must sit in a fixed icon column and never overlap text.
- Use consistent visual weight, black linework, generous internal padding, and a clear subject silhouette.
- For future custom icons, prefer either:
  - user-provided PNG icons processed into workspace assets; or
  - SVG icons generated to match the same bold line weight and simple architectural feel.

## Motion Rules

- Motion should explain the step, not decorate it.
- Default cycle target: around `9000ms` for instructional loops.
- Use staged reveals:
  1. architectural visual appears;
  2. relevant labels/overlays appear;
  3. explanatory cards appear one by one;
  4. final ready/complete state appears.
- Use opacity and simple scan/reveal effects. Avoid moving card groups with CSS `transform` if the SVG group already uses `transform` for positioning.
- Loop only while the pop-up remains open. Include a calm final pause.

## Accessibility

- Every animation must have a reduced-motion state.
- Reduced motion should show the final explanatory state statically.
- Important meaning must not rely only on motion or color.
- Keep text readable and avoid icon/text overlap at prototype size.

## Approved Home Basic Reference

- Current approved prototype: `docs/motion-prototypes/home-basic-v4.svg`.
- Current plan base: `docs/motion-prototypes/home-basic-simple-plan-generated.png`.
- Home Basic icon assets live in `docs/motion-prototypes/icons/`.

Future animations should match this level of simplicity, architectural clarity, and card/icon spacing.
