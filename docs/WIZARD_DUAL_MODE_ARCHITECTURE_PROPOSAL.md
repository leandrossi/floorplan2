# Floorplan2 Dual-Mode Wizard Architecture Proposal

Status: Accepted for implementation planning  
Date: 2026-06-08  
Sources:

- `docs/WIZARD_DUAL_MODE_FUNCTIONAL_SPEC.md`
- `docs/WIZARD_DUAL_MODE_TECHNICAL_ANALYSIS.md`
- Repository inspection of `apps/web`, `apps/api`, `packages/planner`, and `src`

## Context

Floorplan2 already has a shared planning journey backed by Next.js, FastAPI, persisted project/review/proposal/price/checkout records, and the Python planner. The new product requirement is to support two entry contexts without forking the planning engine:

- `self_serve`, shown as cliente final.
- `assisted_sales`, shown as vendedor de alarmas.

The architecture must add separate entry routes, mode-specific wizard behavior, room naming, a user-facing rename from `electric_board` to `alarm_panel_location`, sales role boundaries, and seller checkout-link creation. The core planner, proposal generation, pricing, checkout session, and order flow remain shared.

This proposal converts the functional and technical analysis into an implementable architecture. It closes the product decisions supplied after the blocking questions and leaves no unresolved questions.

## Evidence From Current System

Confirmed facts from the repository:

- `apps/web/src/lib/flow.ts` currently defines steps `qualification`, `upload`, `plan-validation`, `main-entry`, `electric-board`, `risk`, `proposals`, `price`, `checkout`, and `confirmation`.
- `apps/web/src/components/journey/PlanJourney.tsx` owns most wizard behavior in one large component and routes review substages through `ReviewStage = "plan-validation" | "main-entry" | "electric-board"`.
- `apps/web/src/components/journey/MatrixViewport.tsx` already renders `rooms` and `roomsInferred` matrices and can support room highlighting.
- `apps/web/src/app/page.tsx` renders the current public landing page; `LandingPage.tsx` creates a project with `entry_context: "self_serve"`.
- `apps/web/src/app/plan/[projectId]/page.tsx` renders the shared `PlanJourney`.
- `apps/api/app/db/models/projects.py` already persists `Project.entry_context`.
- `apps/api/app/schemas/projects.py` allows `ProjectCreateRequest.entry_context`, and `apps/api/app/routers/projects.py` passes it to `ProjectService.create_self_serve`.
- `apps/api/app/services/admin_service.py` already creates assisted projects with `entry_context = "assisted_sales"` and `current_step = "upload"`.
- `apps/api/app/routers/admin.py` currently gates all admin routes with `require_admin`.
- `apps/api/app/deps.py` currently implements `require_admin` using only `X-Admin-Token`, while `apps/api/app/db/models/users.py` already has `User.role`.
- `apps/api/app/db/models/review.py`, `apps/api/app/schemas/reviews.py`, and `apps/api/app/services/review_service.py` expose and persist `electric_board_json`.
- `apps/api/app/services/review_service.py` passes `electric_board_json` into `PlannerOrchestrator.validate_review()` and `approve_review()`.
- `packages/planner/planner/contracts.py`, `src/services/review_service.py`, `src/services/proposal_service.py`, `src/final_step05_plan_alarm.py`, and `docs/OVERLAY_JSON_CONTRACT.md` still use the `electric_board` name.
- `apps/api/app/services/proposal_service.py` stores planner devices in `Proposal.devices_json` and currently returns device labels without room-name enrichment.
- `apps/api/app/services/admin_service.py` already creates checkout links with the same checkout service used by self-serve checkout.

Inference from those facts:

- A full planner rename from `electric_board` to `alarm_panel_location` would be high risk because the name crosses API, DB, planner contracts, artifacts, overlay docs, and tests.
- The lowest-risk v1 is a compatibility boundary: product/API/UI use `alarm_panel_location`, while planner internals keep `electric_board` until a later cleanup.
- Because the public project creation endpoint currently accepts arbitrary `entry_context`, v1 must explicitly restrict public creation to `self_serve` and move assisted project creation behind a role-gated sales/admin boundary.

## Goals

1. Provide canonical customer and seller routes.
2. Keep a single shared planning pipeline for both modes.
3. Add `room-naming` after plan validation.
4. Replace customer-facing `electric-board` language with `alarm-panel-location`.
5. Preserve planner compatibility by mapping `alarm_panel_location` to legacy `electric_board`.
6. Persist room names, alarm panel marker, and alarm panel criteria in review state.
7. Generate deterministic customer-facing `display_label` values for proposal devices.
8. Delimit seller wizard access by the `sales` role from the first route/API boundary, with `supervisor` kept at dashboard/admin level in v1.
9. Let vendedor v1 create a checkout link only; do not send email yet.
10. Provide a small-slice implementation plan ready for implementation-engineer.

## Non-Goals

- No planner rewrite.
- No full CRM.
- No customer accounts for self-serve.
- No discounts, manual price overrides, or custom pricing negotiation.
- No proposal-only sharing without final price.
- No seller email sending in v1.
- No separate router marker, electric board marker, meter-distance validation, or line-of-sight validation in v1.
- No normalized room tables in v1.

## ADR

### Decision

Build a dual-mode wizard with canonical route-level entry contexts, shared backend workflow, role-gated seller APIs, review-state extensions, and a planner compatibility boundary.

Frontend and public API will use these target step ids:

```text
qualification
upload
plan-validation
room-naming
main-entry
alarm-panel-location
risk
proposals
price
checkout
confirmation
```

The legacy `electric-board` step id and `electric_board_json` field remain as compatibility aliases only. The user-facing product name is `alarm-panel-location`, and the planner boundary maps it back to `electric_board`.

### Consequences

- Implementation can deliver the product change without destabilizing planner validation, approved artifacts, risk generation, proposal generation, and overlay rendering.
- Backend remains the source of truth for review validation, proposal eligibility, price, checkout, and paid-order state.
- The sales route cannot rely on the current global admin token as its only authorization model. It needs role-aware auth before assisted project creation is exposed.
- A later cleanup can rename planner contracts after v1 behavior is verified.

## Route Architecture

### Web Routes

| Route | Mode | Access | Purpose |
| --- | --- | --- | --- |
| `/` | Alias | Public | Redirects to `/cliente-final` for canonicalization and compatibility with the current landing behavior. |
| `/cliente-final` | `self_serve` | Public | Customer landing/start route. No public mode chooser. |
| `/cliente-final/plan/[projectId]` | `self_serve` | Public project resume | Customer wizard route. Must reject or redirect if the stored project is `assisted_sales`. |
| `/plan/[projectId]` | Legacy alias | Public entry, then guarded by project context | Fetches project and redirects to `/cliente-final/plan/[projectId]` or `/vendedor-alarmas/plan/[projectId]` based on stored `entry_context`. |
| `/vendedor-alarmas` | `assisted_sales` | `sales` | Seller start/dashboard route for assisted projects. |
| `/vendedor-alarmas/plan/[projectId]` | `assisted_sales` | `sales` | Seller wizard route. Must reject self-serve projects. Supervisors use `/admin/*`, not the seller wizard, in v1. |
| `/admin/*` | admin operations | `admin` or `supervisor` | Operational/admin management, catalog, fulfillment, and audit views. |

The current root behavior is evidence that `/` is a customer-start entry today. Therefore `/` remains compatible but becomes a redirect to the canonical `/cliente-final`, not a separate mode chooser.

### API Routes

| API | Access | Responsibility |
| --- | --- | --- |
| `POST /api/projects` | Public | Create self-serve projects only. Request must not be able to create `assisted_sales`. |
| `GET /api/projects/{project_id}` | Project-context guard + `X-Entry-Context` | Return project only if route access matches `entry_context`. |
| `PATCH /api/projects/{project_id}/qualification` | Project-context guard + `X-Entry-Context` | Save customer qualification. |
| `POST /api/projects/{project_id}/floorplan-uploads` | Project-context guard + `X-Entry-Context` | Shared upload. |
| `POST /api/projects/{project_id}/planner-runs` | Project-context guard + `X-Entry-Context` | Shared planner run creation. |
| `GET/PATCH /api/projects/{project_id}/review` | Project-context guard + `X-Entry-Context` | Shared review autosave, including room names and alarm panel fields. |
| `POST /api/projects/{project_id}/review/approve` | Project-context guard + `X-Entry-Context` | Shared approval. |
| `POST /api/projects/{project_id}/risk` | Project-context guard + `X-Entry-Context` | Shared risk generation. |
| `GET/POST /api/projects/{project_id}/proposals` | Project-context guard + `X-Entry-Context` | Shared proposal list/generation. |
| `POST /api/projects/{project_id}/proposal-selection` | Project-context guard + `X-Entry-Context` | Shared proposal selection. |
| `POST /api/projects/{project_id}/kit-price-snapshots` | Project-context guard + `X-Entry-Context` | Shared pricing. |
| `POST /api/checkout-sessions` | Self-serve or admin/sales service call | Shared checkout session creation. |
| `POST /api/sales/projects` | `sales` | Create assisted project with `entry_context = assisted_sales`. |
| `GET /api/sales/projects` | `sales` | List assisted projects for seller workflows. |
| `POST /api/sales/projects/{project_id}/checkout-link` | `sales` | Create checkout link for assisted projects. No email send in v1. |
| `GET /api/admin/projects` | `admin` or `supervisor` | Admin/supervisor project list, all contexts. |
| `POST /api/admin/projects/{project_id}/checkout-link` | `admin` or `supervisor` | Admin checkout-link creation/recovery. |

## Boundary Definition

### Frontend Boundary

Owns:

- Route selection and mode-specific shell.
- Mode-specific copy, help density, visual guidance, and navigation affordances.
- Dedicated `RoomNamingStep`.
- Dedicated `AlarmPanelLocationStep`.
- Rendering proposal devices using backend-provided `display_label`.
- Seller compact mode and seller checkout-link action.

Does not own:

- Workflow eligibility.
- Price totals.
- Payment amounts.
- Final validation of room names, markers, or checkout eligibility.
- Device-label generation rules.

### Backend Boundary

Owns:

- Project state and `entry_context`.
- Role-gated access decisions.
- Review persistence and validation.
- Room candidate derivation.
- Room-name validation.
- Alarm panel marker and criteria validation.
- Mapping `alarm_panel_location` to planner `electric_board`.
- Proposal device `display_label` enrichment.
- Proposal, pricing, checkout session, and order source of truth.
- Events and audit trail.

### Planner Boundary

Owns:

- Existing matrix validation.
- Approved review artifact generation.
- Risk/proposal spatial planning.
- Legacy `electric_board` planner input in v1.

Does not own in v1:

- Customer-facing naming.
- Room-name persistence.
- Seller/customer mode behavior.
- Email/link delivery.

### Sales/Admin Boundary

- `sales`: can create/resume assisted projects, upload/replace floorplans before payment, complete wizard tasks, select proposal, create checkout link.
- `supervisor`: can access dashboard/admin project views and admin-level recovery actions. Supervisors do not use `/vendedor-alarmas` or `/api/sales/*` in v1.
- `admin`: can access operational admin tools, catalog, fulfillment, order recovery, and all project contexts.
- Public users cannot create or mutate `assisted_sales` projects.

## Auth And Role Model

Current fact: `require_admin` accepts only `X-Admin-Token`, but `users.role` exists.

Decision:

- Introduce an authenticated actor dependency with `user_id`, `email`, and `role`.
- Add `require_roles(*roles)` and use it from the first sales/admin API route.
- `sales` is required for `/vendedor-alarmas` and `/api/sales/*`.
- `admin` and `supervisor` are required for `/admin/*` and `/api/admin/*`.
- `X-Admin-Token` can remain only as a dev/admin compatibility mechanism, but it must resolve to an actor with an explicit role. It must not authorize seller routes without a role.

Implementation shape:

```python
class AuthenticatedActor(BaseModel):
    user_id: UUID | None
    email: str | None
    role: Literal["customer", "sales", "supervisor", "admin"]
    identifier: str

def require_roles(*roles: str) -> Callable[..., AuthenticatedActor]:
    ...
```

The role check happens before assisted project creation, assisted project resume, and seller checkout-link creation.

### Entry Context Request Boundary

Dedicated wizard routes must send an explicit route intent header:

- `/cliente-final/plan/[projectId]` sends `X-Entry-Context: self_serve`.
- `/vendedor-alarmas/plan/[projectId]` sends `X-Entry-Context: assisted_sales`.

`require_project_context_access` rejects any request where the stored `project.entry_context` does not match `X-Entry-Context`. During the temporary compatibility window, requests without the header keep only the current public behavior for `self_serve`; `assisted_sales` still requires a `sales` actor. This prevents shared wizard APIs from being used to operate a project through the wrong entry route.

## Data Model

### Existing Models Reused

- `projects`: owns `entry_context`, `status`, `current_step`, selected proposal fields, customer/property references.
- `customers`: owns customer name, email, phone, preferred contact channel, source.
- `properties`: owns qualification and service address fields.
- `reviews`: owns review draft/approved state.
- `proposals`: owns generated proposal devices.
- `kit_price_snapshots`, `checkout_sessions`, `orders`: remain the pricing/payment/order source of truth.
- `events`: stores analytics/audit properties.
- `users`: role-bearing identity model.

### Review Additions

Add nullable JSON columns to `reviews`:

```text
room_names_json
alarm_panel_location_json
alarm_panel_criteria_json
```

Keep `electric_board_json` during v1 as a deprecated compatibility alias.

Suggested `room_names_json`:

```json
[
  {
    "room_key": "room_1",
    "source": "detected",
    "raw_id": 1,
    "name": "Dormitorio"
  },
  {
    "room_key": "room_inferred_1",
    "source": "inferred",
    "raw_id": -1,
    "name": "Pasillo"
  }
]
```

Suggested `alarm_panel_criteria_json`:

```json
{
  "same_room_router_electric_confirmed": true,
  "electric_availability_confirmed": true,
  "confirmed_by_role": "sales",
  "confirmed_by_user_id": "uuid-or-null",
  "confirmed_at": "2026-06-08T00:00:00Z"
}
```

Rationale:

- Review state is already project-scoped and JSON-heavy.
- Room ids come from generated matrices, not from a long-lived normalized domain.
- JSON keeps the migration small and reversible.
- Normalization can wait until room-level audit/history/install tasks are required.

### Proposal Device Enrichment

Continue storing devices in `Proposal.devices_json`, but enrich each device before persistence or before response with:

```json
{
  "id": "device-id",
  "device_type": "pir",
  "label": "planner-original-label",
  "display_label": "PIR dormitorio",
  "room_key": "room_1",
  "room_name": "Dormitorio",
  "label_source": "room_name",
  "cell": [12, 8],
  "reasons": []
}
```

`display_label` is the outward-facing label for wizard, proposal, checkout, admin, order, and future seller email surfaces. `label` remains the original planner label.

## API Contracts

### Public Project Create

`POST /api/projects`

Request:

```json
{}
```

Response: existing `ProjectResponse`.

Decision: the public request either omits `entry_context` or accepts only `"self_serve"`. Any attempt to create `"assisted_sales"` through this endpoint returns `403` or `422`.

### Sales Assisted Project Create

`POST /api/sales/projects`

Role: `sales`

Request:

```json
{
  "customer": {
    "full_name": "Ada Lovelace",
    "email": null,
    "phone": null
  },
  "property": {
    "address_line1": null,
    "address_line2": null,
    "city": null,
    "region": null,
    "postal_code": null,
    "country": null
  },
  "property_type": "house",
  "occupancy_type": "main_residence",
  "objective": "prevent_intrusion",
  "city_area": "Lisbon"
}
```

Response: `AdminProjectDetailResponse` or a sales-specific subset with the same project id and status fields.

Rules:

- Creates `entry_context = "assisted_sales"`.
- Allows draft customer email and service address to be missing.
- Sets `current_step = "upload"` when minimum draft data exists.

### Review Response

`GET /api/projects/{project_id}/review`

Response extends current `ReviewResponse`:

```json
{
  "review_id": "uuid",
  "project_id": "uuid",
  "planner_run_id": "uuid",
  "status": "draft",
  "main_entry_json": [10, 4],
  "alarm_panel_location_json": [12, 8],
  "electric_board_json": [12, 8],
  "alarm_panel_criteria_json": {
    "same_room_router_electric_confirmed": true,
    "electric_availability_confirmed": true,
    "confirmed_by_role": "sales",
    "confirmed_by_user_id": "uuid",
    "confirmed_at": "2026-06-08T00:00:00Z"
  },
  "room_candidates": [
    {
      "room_key": "room_1",
      "source": "detected",
      "raw_id": 1,
      "required": true,
      "name": null
    }
  ],
  "room_names_json": [],
  "struct_patch_json": [],
  "validation": {
    "blocking_errors": [],
    "warnings": [],
    "checklist": [],
    "approval_allowed": false
  },
  "artifacts": {}
}
```

Compatibility rule:

- During v1, response may include both `alarm_panel_location_json` and `electric_board_json`.
- They must contain the same cell when both are present.
- UI reads `alarm_panel_location_json` first and falls back to `electric_board_json`.

### Review Autosave

`PATCH /api/projects/{project_id}/review`

Request:

```json
{
  "main_entry_json": [10, 4],
  "alarm_panel_location_json": [12, 8],
  "alarm_panel_criteria_json": {
    "same_room_router_electric_confirmed": true,
    "electric_availability_confirmed": true
  },
  "room_names_json": [
    {
      "room_key": "room_1",
      "name": "Dormitorio"
    }
  ],
  "struct_patch_json": []
}
```

Rules:

- `room_names_json` accepts empty or partial drafts while autosaving.
- Continue/approval/proposal eligibility enforces required names.
- `electric_board_json` is accepted only as a deprecated alias.
- If both `electric_board_json` and `alarm_panel_location_json` are sent with different values, return `409`.

### Review Approval

`POST /api/projects/{project_id}/review/approve`

Additional rules:

- Requires `main_entry_json`.
- Requires `alarm_panel_location_json`.
- Requires alarm panel criteria.
- Requires non-empty unique room names for every required room before proposal generation. Approval may either enforce this directly or expose a blocker that prevents moving past review. The implementation should enforce before proposal generation at minimum.
- Writes approved artifact with both:

```json
{
  "electric_board": [12, 8],
  "alarm_panel_location": [12, 8],
  "alarm_panel_criteria": {}
}
```

### Proposal Response

`GET/POST /api/projects/{project_id}/proposals`

Each device in `ProposalCard.devices` includes:

```json
{
  "id": "device-id",
  "device_type": "magnetic",
  "label": "planner label",
  "display_label": "Magnetico cocina 1",
  "room_key": "room_2",
  "room_name": "Cocina",
  "cell": [6, 18],
  "label_source": "room_name"
}
```

Frontend rule:

- Always display `display_label ?? label ?? generated fallback`.

### Sales Checkout Link

`POST /api/sales/projects/{project_id}/checkout-link`

Role: `sales`

Request:

```json
{
  "kit_price_snapshot_id": "uuid-or-null"
}
```

Response:

```json
{
  "checkout": {
    "checkout_session_id": "uuid",
    "project_id": "uuid",
    "kit_price_snapshot_id": "uuid",
    "checkout_url": "https://...",
    "status": "created",
    "amount_cents": 123400,
    "currency": "EUR",
    "expires_at": "2026-06-09T00:00:00Z"
  },
  "delivery": {
    "mode": "link_only",
    "email_status": "not_sent"
  }
}
```

Rules:

- V1 creates checkout link only.
- V1 does not send email.
- The UI must say "Create checkout link" or equivalent, not "Send email".
- Future email support can add `Email(kind="assisted_proposal")` and change `delivery.mode` to `email`.

## Room Naming Decisions

Closed decisions:

- Room names start empty.
- The user/seller must complete them explicitly.
- Names are persisted against stable `room_key`, not just free text.
- Duplicate names are blocked in v1.
- Empty names block proposal generation.
- The frontend may show examples such as `Dormitorio`, `Cocina`, `Living`, `Garage`, `Pasillo`, but examples are not saved automatically.
- Saved room names are used for proposal devices, price support views, checkout/order detail, admin, and future email surfaces.

Stable key derivation:

- `rooms > 0` becomes `room_<id>`.
- `rooms_inferred < 0` becomes `room_inferred_<abs(id)>`.
- If `rooms_inferred` is stored as positive values in an artifact, normalize it deterministically as `room_inferred_<id>`.

Backend validation:

- Required room candidates are detected or inferred interior rooms that can contain devices.
- Required names must be non-empty after trimming.
- Duplicate comparison is case-insensitive and whitespace-normalized.
- Backend returns field-level errors where possible.

Proposal invalidation:

- If room names change after proposals are generated and before payment, invalidate generated proposals, price snapshots, and checkout sessions tied to the prior room names.
- After payment, customer wizard changes are blocked; admin revision flow handles exceptions.

## Alarm Panel Location Decisions

Closed decisions:

- User-facing step id: `alarm-panel-location`.
- User-facing title/label: `Donde ponemos el panel de alarmas`.
- This is a rename of the old `electric_board` process, not a new spatial planning process.
- The marker remains a single interior-cell marker.
- V1 does not add separate router and electric markers.
- V1 does not add meter-distance or line-of-sight validation.
- The selected marker is persisted as `alarm_panel_location_json`.
- The same marker is mirrored to `electric_board_json` for planner compatibility.
- Alarm panel criteria are confirmation metadata, not a separate planner input.

Criteria:

- `same_room_router_electric_confirmed = true`
- `electric_availability_confirmed = true`
- `confirmed_by_role = customer | sales | supervisor | admin`
- `confirmed_by_user_id = null` for public customer, actual user id for authenticated seller/admin if available.

Backend enforcement:

- Cannot move past the alarm panel step without a marker and criteria confirmation.
- Approval/proposal generation remains blocked if the marker is missing.
- Planner receives the marker as legacy `electric_board`.

## Display Label Decisions

Closed decisions:

- Proposal devices expose `display_label`.
- UI, checkout, order/admin detail, and future emails prefer `display_label`.
- Original planner `label` is preserved.
- Format: `<device type display name> <room name>`.
- If more than one device of the same type is in the same room, append deterministic numbers.
- If only one device of that type is in that room, no number is appended.
- Fallback room label is `Other` in English and `Otro` in Spanish only when a device cannot be mapped despite required room names.

Device type display mapping:

```text
pir -> PIR
magnetic -> Magnetico
pircam -> PIRCAM
panel -> Panel
keyboard -> Teclado
siren_indoor -> Sirena interior
siren_outdoor -> Sirena exterior
unknown -> title-cased device_type
```

Algorithm:

1. Resolve each device to a `room_key`.
2. Prefer explicit planner `room_id` if present and mapped.
3. Otherwise use device `cell` against `rooms`.
4. If no exact room exists, inspect neighboring interior cells in deterministic order: up, right, down, left.
5. For door/window devices between two rooms, assign to the other adjacent room when one adjacent room already has a same-opening assignment; otherwise choose first adjacent room by deterministic `room_key` order.
6. Resolve `room_key` to saved `room_name`.
7. Build base label.
8. Group by `(device_type, room_key)`.
9. If group size is greater than one, sort by `(row, col, id)` and append `1..N`.
10. Store label metadata in `Proposal.technical_metadata_json` when fallback or ambiguity occurs.

Examples:

- One PIR in Dormitorio: `PIR dormitorio`.
- Two magnetics in Cocina: `Magnetico cocina 1`, `Magnetico cocina 2`.

## Seller Checkout-Link Decision

Closed decisions:

- Vendedor v1 creates a checkout link only.
- Vendedor v1 does not send an email through the backend.
- The architecture leaves an extension point for future email delivery using the existing email adapter and `Email` table.

Future extension:

- Add `Email(kind="assisted_proposal")`.
- Add `POST /api/sales/projects/{project_id}/proposal-email`.
- Reuse the checkout link response and email adapter.
- Record `assisted_proposal_email_sent` and `assisted_proposal_email_failed`.

Current v1 event:

- `assisted_checkout_link_created`
- Include `entry_context`, `project_id`, `checkout_session_id`, `kit_price_snapshot_id`, `actor_role`, and `actor_id` where available.

## Compatibility Strategy For `electric_board` And `alarm_panel_location`

V1 uses a compatibility boundary:

- UI step id: `alarm-panel-location`.
- API preferred field: `alarm_panel_location_json`.
- DB preferred field: `reviews.alarm_panel_location_json`.
- DB compatibility field: `reviews.electric_board_json`.
- Planner input: `electric_board`.
- Approved artifact: write both `electric_board` and `alarm_panel_location`.

Read path:

1. Load review.
2. If `alarm_panel_location_json` exists, use it.
3. Else if `electric_board_json` exists, use it and expose it as `alarm_panel_location_json`.
4. Return both fields during v1.

Write path:

1. Accept `alarm_panel_location_json`.
2. Mirror it to `electric_board_json`.
3. Accept `electric_board_json` only for old clients.
4. Reject conflicting values.

Planner path:

1. Review service validates marker as an interior cell using existing planner validation.
2. Review service calls planner with `electric_board=alarm_panel_location_json`.
3. Approved artifact includes both names.
4. Risk/proposal services keep reading `electric_board` until phase 2 cleanup.

Cleanup phase after v1:

- Rename planner contracts.
- Update approved artifact contract and overlay docs.
- Backfill or migrate stored artifacts if needed.
- Remove deprecated response field only after all clients are migrated.

## Proposed Implementation Slices

### Slice 1: Role-Aware Access Boundary

Dependencies: none.

Work:

- Introduce `AuthenticatedActor`.
- Add `require_roles`.
- Gate `/api/sales/*` with `sales`.
- Gate `/api/admin/*` with `admin` or `supervisor`.
- Ensure public `POST /api/projects` can only create `self_serve`.
- Add project-context access checks so assisted projects cannot be mutated from public routes.

Validation:

- Public cannot create `assisted_sales`.
- Sales can create assisted project.
- Customer route cannot open assisted project.
- Sales route cannot open self-serve project. Supervisors use admin paths rather than the seller wizard in v1.

### Slice 2: Canonical Routes And Step Contract

Dependencies: Slice 1 for seller route guard.

Work:

- Add `/cliente-final`.
- Redirect `/` to `/cliente-final`.
- Add `/cliente-final/plan/[projectId]`.
- Add `/vendedor-alarmas`.
- Add `/vendedor-alarmas/plan/[projectId]`.
- Keep `/plan/[projectId]` as legacy context-aware redirect.
- Update `JourneyStep` to add `room-naming` and `alarm-panel-location`.
- Keep `electric-board` as a legacy alias in `stepForProject()`.

Validation:

- Root redirects to customer route.
- Customer start creates `self_serve`.
- Seller start creates or opens `assisted_sales`.
- Legacy `/plan/[projectId]` redirects based on stored `entry_context`.

### Slice 3: Review Persistence Migration

Dependencies: Slice 2 can proceed in parallel but UI fields need this slice.

Work:

- Add JSON columns to `reviews`.
- Extend `ReviewUpdateRequest` and `ReviewResponse`.
- Extend admin/sales review responses.
- Mirror `alarm_panel_location_json` and `electric_board_json`.
- Persist `alarm_panel_criteria_json`.
- Persist `room_names_json`.

Validation:

- Alembic migration applies and downgrades.
- Old review clients using `electric_board_json` still work.
- New clients receive `alarm_panel_location_json`.
- Conflicting alias writes return `409`.

### Slice 4: Room Candidate Derivation

Dependencies: Slice 3.

Work:

- Extend review bundle adapter/service logic to derive room candidates from `rooms` and `rooms_inferred`.
- Return room candidates in `ReviewResponse`.
- Do not duplicate full room matrices in the API response when the artifact already carries them.
- Add validation for empty and duplicate names.

Validation:

- Fixture review bundle returns expected room candidates.
- Empty names are allowed as drafts.
- Proposal generation is blocked when required names are missing.
- Duplicate names are blocked.

### Slice 5: Room Naming UI

Dependencies: Slices 2, 3, 4.

Work:

- Add `RoomNamingStep`.
- Add selected-room highlight to `MatrixViewport`.
- Start all room-name inputs empty.
- Show examples without auto-saving them.
- Add autosave through review PATCH.
- For assisted mode, add fast keyboard-friendly editing and bulk "confirm completed names" behavior only after all inputs are non-empty.

Validation:

- User cannot continue with empty required room names.
- Duplicate names show field-level error.
- Room selection highlights the matrix.
- Assisted UI is compact.

### Slice 6: Alarm Panel Location Rename And Compatibility

Dependencies: Slices 2, 3.

Work:

- Rename frontend state/copy from board to alarm panel.
- Add `AlarmPanelLocationStep`.
- Add confirmation controls for same-room router/electric and electric availability.
- Save `alarm_panel_location_json` and criteria.
- Mirror to legacy `electric_board_json`.
- Approved artifact writes both names.

Validation:

- UI label is `Donde ponemos el panel de alarmas`.
- Marker must be an interior cell.
- Continue is blocked until marker and criteria are present.
- Planner approval still succeeds using legacy `electric_board`.

### Slice 7: Proposal Device Display Labels

Dependencies: Slices 3, 4, 5.

Work:

- Add backend room resolver helper.
- Enrich proposal devices with `display_label`.
- Preserve original `label`.
- Store ambiguity/fallback metadata.
- Update web/admin/order surfaces to prefer `display_label`.

Validation:

- Single device label has no suffix.
- Duplicate same-type same-room labels are numbered.
- Labels are stable across repeated proposal list calls.
- Fallback uses `Other` or `Otro`.

### Slice 8: Seller Checkout Link

Dependencies: Slices 1, 2, pricing/proposal existing flow.

Work:

- Add `/api/sales/projects/{project_id}/checkout-link`.
- Reuse existing checkout session creation.
- Require selected proposal, valid price snapshot, customer name/email, and service address before link creation.
- Return link-only delivery metadata.
- Add seller UI action on price surface.

Validation:

- Missing customer email blocks link creation.
- Missing service address blocks link creation.
- Paid project cannot receive another checkout link.
- Event `assisted_checkout_link_created` is recorded.

### Slice 9: Mode-Specific Copy, Guidance, And Navigation

Dependencies: Slices 2, 5, 6.

Work:

- Add mode-aware content config keyed by `entry_context`.
- Cliente final gets high-guidance panels and visual assets.
- Vendedor gets compact panels and eligible-step navigation.
- Ensure visual assets lazy-load and have static alternatives.

Validation:

- Self-serve sees detailed guidance.
- Assisted sales sees compact guidance.
- Both modes remain usable on mobile.
- Tracking failures do not block actions.

### Slice 10: Analytics And Observability

Dependencies: prior slices.

Work:

- Add `entry_context` to frontend and backend events.
- Add events for room naming, alarm panel location, criteria confirmation, and assisted checkout link creation.
- Add service-side event helper that enriches events from project context.

Validation:

- Review/proposal/checkout events include `entry_context`.
- Event failures do not block primary actions.

## Alternatives Considered

### Full planner rename now

Rejected for v1. It touches planner contracts, review validation, approved artifacts, risk/proposal services, overlays, Streamlit-era modules, and tests. The compatibility boundary delivers the product rename with lower risk.

### Normalize room names into a `rooms` table

Rejected for v1. Room ids are generated per artifact and are not stable domain entities across projects. JSON review state is enough until room-level analytics or installation tasks require normalization.

### Use `/admin/projects` directly for seller wizard

Rejected as the primary v1 boundary. The seller role must be delimited from the initial route and API boundary. The implementation may reuse `AdminService` internally, but the external route should be `/api/sales/*`.

### Send seller proposal email in v1

Rejected by product decision. V1 creates a checkout link only and leaves backend email as a future extension.

## Risks And Mitigations

| Risk | Mitigation |
| --- | --- |
| Public endpoint can create assisted projects because `entry_context` is currently accepted. | Restrict public `POST /api/projects` to `self_serve`; create assisted projects only through role-gated sales/admin APIs. |
| Role model exists in DB but current auth uses only `X-Admin-Token`. | Implement `require_roles` first; map any compatibility token to an explicit actor role. |
| Deep rename of `electric_board` breaks planner and artifacts. | Use alias strategy and map only at backend/planner boundary. |
| Empty room names increase drop-off. | Show examples, progress state, and clear required-field errors; do not auto-fill. |
| Room matrices can be large. | Return candidates in API, keep full matrices in artifacts already fetched by the frontend. |
| Device-to-room mapping is ambiguous for openings. | Use deterministic adjacency rules and store metadata for fallback/ambiguity. |
| Room-name changes can stale proposals/prices. | Invalidate generated proposals, price snapshots, and checkout sessions before payment. |
| Vendedor UI may imply email is sent when only a link is created. | UI copy must say checkout link, and response includes `delivery.mode = "link_only"`. |
| Legacy `/plan/[projectId]` may expose assisted projects publicly. | Make it a context-aware redirect with server/API access checks. |
| Visual guidance can slow the assisted flow. | Collapse help by default in assisted mode. |

## Validation And Observability

Backend validation:

- Alembic migration up/down.
- Project creation route restrictions.
- Role checks for sales/admin.
- Review response includes room candidates and new fields.
- Review autosave mirrors alarm panel aliases.
- Approval/proposal generation blocks missing room names, missing alarm panel marker, or missing criteria.
- Proposal device labels are deterministic.
- Checkout-link creation reuses checkout session model and blocks missing customer/property data.

Frontend validation:

- Route redirects and guards.
- `stepForProject()` handles `room-naming`, `alarm-panel-location`, and legacy `electric-board`.
- Room naming blocks empty/duplicate names.
- Alarm panel step blocks missing marker/criteria.
- Proposal and price use `display_label`.
- Self-serve and assisted mode render different density/copy.

End-to-end validation:

- Self-serve happy path: `/cliente-final` -> upload -> review -> room naming -> main entry -> alarm panel -> risk -> proposals -> price -> checkout.
- Assisted happy path: `/vendedor-alarmas` -> create assisted project -> upload -> review -> room naming -> main entry -> alarm panel -> proposals -> price -> checkout link.
- Legacy resume: `/plan/[projectId]` redirects correctly based on stored context.

Observability:

- Add `entry_context`, `project_id`, and `step` to wizard events.
- Add `room_naming_confirmed`, `alarm_panel_location_saved`, `alarm_panel_criteria_confirmed`, and `assisted_checkout_link_created`.
- Record validation blockers and checkout-link blockers as event properties.

## Rollback Plan

If frontend route rollout fails:

- Keep `/plan/[projectId]` and `/` compatibility routes active.
- Redirect `/cliente-final` back to the current landing implementation.
- Disable `/vendedor-alarmas` route behind the role guard.

If review-field rollout fails:

- Continue reading/writing `electric_board_json`.
- Ignore new JSON fields in response.
- Leave migration columns nullable so old flows remain valid.

If proposal-label enrichment fails:

- Fall back to existing planner `label`.
- Do not change pricing totals or checkout state.

If seller checkout-link rollout fails:

- Keep admin checkout-link creation available to admin/supervisor.
- Hide seller link action while preserving assisted project creation/resume.

## Implementation Checklist

### Access And Routes

- [ ] Add `AuthenticatedActor`.
- [ ] Add `require_roles`.
- [ ] Gate `/api/sales/*` with `sales`.
- [ ] Gate `/api/admin/*` with `admin` and `supervisor`.
- [ ] Restrict public `POST /api/projects` to `self_serve`.
- [ ] Add `/cliente-final`.
- [ ] Redirect `/` to `/cliente-final`.
- [ ] Add `/cliente-final/plan/[projectId]`.
- [ ] Add `/vendedor-alarmas`.
- [ ] Add `/vendedor-alarmas/plan/[projectId]`.
- [ ] Convert `/plan/[projectId]` into a context-aware redirect.

### Wizard Flow

- [ ] Update `JourneyStep`.
- [ ] Add `room-naming`.
- [ ] Add `alarm-panel-location`.
- [ ] Keep `electric-board` alias in flow mapping.
- [ ] Split `ReviewStep` responsibilities or add dedicated subcomponents.
- [ ] Add mode-aware copy/config.
- [ ] Add assisted compact mode.

### Review Data

- [ ] Add `room_names_json`.
- [ ] Add `alarm_panel_location_json`.
- [ ] Add `alarm_panel_criteria_json`.
- [ ] Keep and mirror `electric_board_json`.
- [ ] Extend review schemas.
- [ ] Extend admin/sales review schemas.
- [ ] Add conflict validation for alias mismatch.
- [ ] Write approved artifacts with both legacy and new names.

### Room Naming

- [ ] Derive room candidates from `rooms`.
- [ ] Derive inferred room candidates from `rooms_inferred`.
- [ ] Return room candidates in `ReviewResponse`.
- [ ] Render `RoomNamingStep`.
- [ ] Keep initial names empty.
- [ ] Add empty-name validation.
- [ ] Add duplicate-name validation.
- [ ] Add room highlight in `MatrixViewport`.
- [ ] Invalidate proposals/prices/checkouts when names change before payment.

### Alarm Panel Location

- [ ] Rename UI copy to alarm panel language.
- [ ] Persist `alarm_panel_location_json`.
- [ ] Persist criteria confirmation.
- [ ] Mirror marker to `electric_board_json`.
- [ ] Pass marker to planner as `electric_board`.
- [ ] Block continue without marker and criteria.

### Proposal Labels

- [ ] Add room resolver helper.
- [ ] Add deterministic display-label generator.
- [ ] Enrich proposal devices with `display_label`.
- [ ] Preserve planner `label`.
- [ ] Store fallback metadata.
- [ ] Update proposal UI to prefer `display_label`.
- [ ] Update price/order/admin surfaces to prefer `display_label` where devices are shown.

### Seller Checkout Link

- [ ] Add `/api/sales/projects`.
- [ ] Add `/api/sales/projects/{project_id}/checkout-link`.
- [ ] Reuse checkout session service.
- [ ] Require selected proposal and valid price snapshot.
- [ ] Require customer name/email and service address before link creation.
- [ ] Return `delivery.mode = "link_only"`.
- [ ] Add seller UI action.
- [ ] Record `assisted_checkout_link_created`.

### Tests

- [ ] Backend auth/role tests.
- [ ] Public project creation cannot create assisted projects.
- [ ] Sales project creation sets `entry_context = assisted_sales`.
- [ ] Review migration test.
- [ ] Review alias compatibility test.
- [ ] Room candidate derivation test.
- [ ] Room naming validation tests.
- [ ] Alarm panel criteria validation tests.
- [ ] Proposal display-label tests.
- [ ] Seller checkout-link blocker tests.
- [ ] Frontend flow mapping tests.
- [ ] Frontend route guard tests.
- [ ] Frontend room naming tests.
- [ ] Frontend alarm panel step tests.
- [ ] E2E self-serve happy path.
- [ ] E2E assisted-sales link path.
