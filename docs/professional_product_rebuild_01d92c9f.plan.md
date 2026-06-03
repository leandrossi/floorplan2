---
name: Professional Product Rebuild
overview: "Rebuild the MVP into a professional sales-oriented product: a modern frontend, backend API, database, persistent artifacts, analytics, final kit pricing, checkout, and confirmation email flow. Keep the existing Python floorplan/planner pipeline as the core engine instead of rewriting the hardest validated logic."
todos:
  - id: define-funnel
    content: Define final-price checkout funnel, required client data, pricing policy, confirmation email, and sales handoff rules.
    status: pending
  - id: design-data-model
    content: Design Postgres schema for customers, properties, projects, uploads, planner runs, reviews, proposals, payments, orders, and events.
    status: pending
  - id: extract-planner-api
    content: Wrap the existing Python planner/services behind backend-safe interfaces callable from FastAPI.
    status: pending
  - id: build-backend
    content: Create FastAPI endpoints, persistence, object storage integration, processing status, and payment session creation.
    status: pending
  - id: build-frontend
    content: Create the premium React wizard focused on guided upload, review, proposal comparison, final kit pricing, and checkout.
    status: pending
  - id: add-sales-ops
    content: Add sales/admin handoff view or CRM integration for paid orders.
    status: pending
  - id: measure-iterate
    content: Instrument the funnel and run user testing before optimizing copy, layout, price framing, and checkout friction.
    status: pending
isProject: false
---

# Professional Product Rebuild Plan

## Current Ground Truth

The existing app is already a working Streamlit wizard, not just a script. The main flow lives in [`src/app.py`](src/app.py) and moves through:

```mermaid
flowchart LR
  Intro --> Upload
  Upload --> Processing
  Processing --> Review
  Review --> ReviewMarkers
  ReviewMarkers --> Risk
  Risk --> Proposal
  Proposal --> Kit
  Kit --> Restart
```

Important current files to preserve and wrap:

- [`src/application/navigation.py`](src/application/navigation.py): current wizard step order and entry rules.
- [`src/application/wizard_state.py`](src/application/wizard_state.py): session-only state; this becomes persisted process state in the new product.
- [`src/services/workspace_service.py`](src/services/workspace_service.py): file-based per-session artifact storage; this becomes object storage plus DB metadata.
- [`src/services/floorplan_processing_service.py`](src/services/floorplan_processing_service.py): upload-to-analysis pipeline boundary.
- [`src/services/proposal_service.py`](src/services/proposal_service.py): proposal generation and rendered device overlay.
- [`src/services/kit_service.py`](src/services/kit_service.py): final kit summary; this becomes the checkout/quote surface.

The main gap is product infrastructure around the funnel: no user identity, no database, no lead/customer record, no durable process tracking, no payment intent, no analytics events, and no sales handoff.

## Locked Product Assumptions

These decisions are now fixed for the next planning layer:

- Primary buyer: direct homeowner or resident buying for their own property.
- Secondary mode: sales-assisted usage, where a security company salesperson can use the same product with a client.
- Main conversion: the user pays the final kit price after choosing the recommended product package.
- No paid diagnostic: the diagnosis, proposal, and kit recommendation are part of the conversion experience, not the paid product.
- No deposit model: do not ask for a percentage or reservation fee. The payment happens at the end for the full kit price.
- Post-payment promise: send an email with order details, selected kit, proposal summary, and next steps.

This changes the product shape. The system must build enough trust before checkout for the user to buy the full kit, and the final price must feel justified by the personalized recommendation.

## Target Product Flow

Design the new journey around reducing resistance until the user is comfortable paying the final kit price.

```mermaid
flowchart TD
  Landing[Premium Landing] --> SoftQualification[Soft Qualification]
  SoftQualification --> Upload[Upload Floorplan]
  Upload --> Analysis[Automated Analysis]
  Analysis --> GuidedReview[Guided Review]
  GuidedReview --> RiskStory[Risk Story]
  RiskStory --> Proposal[Interactive Proposal]
  Proposal --> FinalPrice[Final Kit Price]
  FinalPrice --> Checkout[Checkout]
  Checkout --> ConfirmationEmail[Confirmation Email]
  ConfirmationEmail --> SalesOps[Sales Handoff]
  SalesOps --> Installation[Installation Process]
```

Key principle: do not ask for all client information up front. Capture only what increases confidence at that moment:

- Before upload: property type, approximate city/zone, reason for interest.
- Before proposal reveal: name, email/phone, consent to save the plan.
- Before checkout: address, selected kit/proposal, final price, payment details.
- After checkout: confirmation email, order details, and operational details for sales/install team.

## Buyer Modes

Mode 1: direct homeowner self-serve

- The app speaks directly to the homeowner.
- It avoids alarm jargon and positions the result as a personalized protection plan.
- It asks for data progressively, only when the next step makes sense.
- It closes with a clear checkout CTA after the user has seen the proposed kit and final price.

Mode 2: sales-assisted flow

- The salesperson can create or open a customer project.
- The same planner and proposal views are reused.
- Sales can help upload the floorplan, correct the review, explain the proposal, and send a checkout link.
- The customer-facing artifact should be shareable: a clean proposal page or checkout link, not a Streamlit session.

Do not build two separate products. Build one product model with two entry contexts:

- `self_serve`: customer starts alone.
- `assisted_sales`: salesperson starts or manages the process.

## Final-Price Checkout Logic

Payment is only requested after the product value is visible and the final kit price is shown.

Checkout should require:

- A selected proposal level: Basic, Recommended, or Maximum.
- A generated kit summary.
- A final kit price.
- Customer identity: name, email, phone.
- Property location: enough information for sales/install feasibility.
- A clear next step after payment: confirmation email, order summary, sales contact, and installation/scheduling instructions.

Checkout should not require:

- Payment before upload.
- Payment before diagnosis.
- Payment before seeing the recommendation.
- Full installation contract details before the customer has chosen to continue.

Open commercial details to define before coding:

- How final kit prices are calculated from device counts and selected security level.
- Whether installation/service fees are included in the kit price or handled after checkout.
- Whether taxes, shipping, and discounts are shown.
- Whether online payment is available immediately or starts as a manual order-confirmation flow.
- What exact email is sent after payment.

Default pricing decision until changed:

- Price source: device price catalog.
- Checkout scope: hardware kit only.
- Calculation: proposal device counts multiplied by catalog unit prices.
- Installation: handled after payment by sales/install team, not included in the first checkout price unless explicitly added later.
- Email: sent after successful payment with customer details, selected kit, itemized devices, total paid, floorplan/proposal reference, and next steps.

## Checkout Data Capture

The checkout form should ask only for data needed to complete the purchase and follow up:

- Full name.
- Email for confirmation.
- Phone or WhatsApp for sales/install coordination.
- Property address or service location.
- Selected security level.
- Selected kit line items.
- Final price, currency, taxes/fees if applicable.
- Acceptance of terms needed for purchase and follow-up.

Do not ask for low-value fields during checkout. Anything operational but not needed to pay can be collected after the order is confirmed.

## Confirmation Email Requirements

After successful payment, send one customer-facing email immediately.

Email content:

- Clear subject: order confirmed for the home protection kit.
- Customer name.
- Order number.
- Selected protection level.
- Itemized kit: device name, quantity, unit price, subtotal.
- Total paid.
- Property/service address.
- Link to proposal summary if available.
- What happens next: sales/install team will contact them, expected response time, and what information they may need.
- Support contact.

Store email delivery status in the database. A paid order without a sent confirmation email must be visible to sales/admin.

## Architecture Direction

Build a new product stack and reuse the Python planner as an internal service.

Recommended default stack:

- Frontend: Next.js or Remix with React, TypeScript, Tailwind, shadcn/ui/Radix, Framer Motion for premium interactions.
- Backend API: Python FastAPI, because it can directly call the existing planner code with minimal friction.
- Database: Postgres.
- Object storage: S3-compatible storage for uploads, generated overlays, reports, and proposal exports.
- Background jobs: start simple with a Python worker/RQ/Celery only when async processing is needed.
- Payments: provider adapter for final kit checkout; Stripe if available in the market, otherwise Mercado Pago or local equivalent.
- Analytics: first-party event table in Postgres plus optional product analytics later.

```mermaid
flowchart LR
  WebApp[React Web App] --> Api[FastAPI Backend]
  Api --> Db[(Postgres)]
  Api --> Storage[(Object Storage)]
  Api --> Planner[Existing Python Planner]
  Planner --> Storage
  Api --> Payments[Payment Provider]
  Api --> Sales[Sales CRM Or Admin]
```

## Data Model

Start with a DB schema that reflects the sales process, not just technical artifacts.

Core entities:

- `users`: optional account identity or anonymous-to-known user transition.
- `customers`: name, phone, email, preferred contact channel.
- `properties`: address or approximate location, property type, size hints, occupancy context.
- `projects`: one customer/property planning process.
- `floorplan_uploads`: original files, normalized previews, source metadata.
- `planner_runs`: processing status, errors, pipeline version, timing.
- `reviews`: corrections, markers, approved matrix snapshot.
- `proposals`: security level, devices, kit, generated overlay/report paths.
- `products`: sellable devices with SKU, name, category, and active status.
- `price_catalog_items`: unit prices by product/SKU, currency, effective dates.
- `kit_line_items`: proposal-derived checkout lines with quantity, unit price, subtotal.
- `checkout_sessions`: final amount, currency, payment provider, status.
- `orders`: paid order, selected proposal, kit price, operational handoff status.
- `emails`: confirmation email payload, provider status, sent timestamp, failure reason.
- `events`: funnel analytics, step timing, drop-off, validation failures, CTA clicks.

Do not treat Streamlit session state as a migration target. Treat it as a prototype of the workflow and design a clean persisted model from the product journey.

## Database Schema V1

Use Postgres as the source of truth for customers, projects, processing state, pricing, checkout, orders, and events. Store large files in object storage and reference them by URI.

### `users`

Purpose: optional login identity for sales/admin and future customer accounts.

Fields:

- `id`: UUID primary key.
- `email`: unique, nullable for early admin bootstrap if needed.
- `role`: `customer`, `sales`, `admin`.
- `status`: `active`, `disabled`.
- `created_at`, `updated_at`.

Rules:

- Self-serve customers do not need a user account for first checkout.
- Sales/admin users should authenticate before accessing assisted projects.

### `customers`

Purpose: buyer/contact record.

Fields:

- `id`: UUID primary key.
- `user_id`: nullable FK to `users`.
- `full_name`.
- `email`.
- `phone`.
- `preferred_contact_channel`: `email`, `phone`, `whatsapp`.
- `source`: `self_serve`, `assisted_sales`, `imported`.
- `created_at`, `updated_at`.

Rules:

- A customer can exist before checkout if sales creates the project.
- In self-serve mode, customer can be created at checkout.
- Email is required for paid checkout because confirmation email is mandatory.

### `properties`

Purpose: property/service location being protected.

Fields:

- `id`: UUID primary key.
- `customer_id`: nullable FK to `customers`.
- `property_type`: `house`, `apartment`, `small_business`, `other`, `unknown`.
- `occupancy_type`: `main_residence`, `second_home`, `rental`, `business`, `unknown`.
- `objective`: `prevent_intrusion`, `protect_family`, `protect_valuables`, `upgrade_alarm`, `not_sure`, `other`.
- `city_area`: approximate location from soft qualification.
- `address_line1`, `address_line2`, `city`, `region`, `postal_code`, `country`.
- `created_at`, `updated_at`.

Rules:

- `city_area` can exist before full address.
- Full service address is required before checkout.

### `projects`

Purpose: one protection planning process for one property.

Fields:

- `id`: UUID primary key.
- `customer_id`: nullable FK to `customers`.
- `property_id`: nullable FK to `properties`.
- `entry_context`: `self_serve`, `assisted_sales`.
- `status`: `started`, `qualified`, `uploaded`, `processing`, `review`, `approved`, `diagnosed`, `proposal_ready`, `priced`, `checkout_started`, `paid`, `abandoned`, `failed`, `cancelled`.
- `current_step`: current customer journey screen slug.
- `selected_proposal_id`: nullable FK to `proposals`.
- `selected_security_level`: `basic`, `recommended`, `maximum`.
- `created_by_user_id`: nullable FK to `users` for sales-assisted flow.
- `created_at`, `updated_at`, `completed_at`.

Rules:

- `project.status` is the high-level funnel state.
- Detailed processing state belongs in `planner_runs`.
- A self-serve project may be anonymous until checkout.

### `floorplan_uploads`

Purpose: uploaded source files and previews.

Fields:

- `id`: UUID primary key.
- `project_id`: FK to `projects`.
- `original_filename`.
- `mime_type`.
- `file_size_bytes`.
- `checksum_sha256`.
- `storage_uri`.
- `preview_storage_uri`.
- `validation_status`: `pending`, `valid`, `invalid`.
- `validation_error`.
- `created_at`.

Rules:

- Do not store file bytes in Postgres.
- A project can have multiple uploads, but one active upload should be used for the current planner run.

### `planner_runs`

Purpose: durable record of the floorplan processing pipeline.

Fields:

- `id`: UUID primary key.
- `project_id`: FK to `projects`.
- `floorplan_upload_id`: FK to `floorplan_uploads`.
- `status`: `queued`, `running`, `succeeded`, `failed`, `cancelled`.
- `pipeline_version`.
- `planner_version`.
- `started_at`, `finished_at`.
- `duration_ms`.
- `error_code`.
- `error_message`.
- `workspace_prefix`: object storage prefix or internal run prefix.
- `created_at`.

Rules:

- Each upload analysis creates a new planner run.
- Pipeline artifacts are linked through `artifacts`.
- Never overwrite historical planner run records.

### `artifacts`

Purpose: references to generated files and durable processing outputs.

Fields:

- `id`: UUID primary key.
- `project_id`: FK to `projects`.
- `planner_run_id`: nullable FK to `planner_runs`.
- `kind`: `upload`, `upload_preview`, `roboflow_json`, `review_bundle`, `review_preview`, `review_approved`, `corrected_preview`, `risk_overlay`, `proposal_json`, `proposal_report`, `proposal_overlay`, `kit_summary`, `checkout_snapshot`.
- `storage_uri`.
- `mime_type`.
- `checksum_sha256`.
- `metadata_json`.
- `created_at`.

Rules:

- Use artifacts to keep the DB queryable without storing blobs in DB.
- Artifacts must be immutable once attached to paid orders.

### `reviews`

Purpose: approved review state needed to generate risk/proposal.

Fields:

- `id`: UUID primary key.
- `project_id`: FK to `projects`.
- `planner_run_id`: FK to `planner_runs`.
- `status`: `draft`, `approved`, `rejected`.
- `main_entry_json`: row/column marker.
- `electric_board_json`: row/column marker.
- `struct_patch_json`.
- `validation_summary_json`.
- `approved_by_user_id`: nullable FK to `users`.
- `approved_at`.
- `created_at`, `updated_at`.

Rules:

- Draft corrections can be autosaved here or in a separate draft table if needed.
- Proposal generation uses only approved reviews.

### `proposals`

Purpose: generated package options.

Fields:

- `id`: UUID primary key.
- `project_id`: FK to `projects`.
- `planner_run_id`: FK to `planner_runs`.
- `review_id`: FK to `reviews`.
- `security_level`: `basic`, `recommended`, `maximum`.
- `planner_security_code`: `min`, `optimal`, `max`.
- `status`: `generating`, `ready`, `failed`, `archived`.
- `device_counts_json`.
- `devices_json`.
- `summary_text`.
- `overlay_artifact_id`: nullable FK to `artifacts`.
- `proposal_artifact_id`: nullable FK to `artifacts`.
- `report_artifact_id`: nullable FK to `artifacts`.
- `generated_at`.
- `created_at`, `updated_at`.

Rules:

- Generate and store each package level independently.
- Selected package is referenced from `projects.selected_proposal_id`.

### `products`

Purpose: sellable catalog devices.

Fields:

- `id`: UUID primary key.
- `sku`: unique.
- `device_type`: matches planner device type such as `panel`, `keyboard`, `magnetic`, `pir`, `pircam`, `siren_indoor`, `siren_outdoor`.
- `name`.
- `description`.
- `category`.
- `active`: boolean.
- `created_at`, `updated_at`.

Rules:

- Planner device types must map to active products before checkout.
- If a device has no active product mapping, pricing must fail clearly before checkout.

### `price_catalog_items`

Purpose: unit prices used to calculate final kit price.

Fields:

- `id`: UUID primary key.
- `product_id`: FK to `products`.
- `currency`.
- `unit_price_cents`.
- `effective_from`.
- `effective_to`: nullable.
- `active`: boolean.
- `created_at`, `updated_at`.

Rules:

- Use integer cents, not floats.
- Checkout stores a price snapshot so later catalog changes do not alter paid orders.

### `kit_price_snapshots`

Purpose: immutable price calculation for a selected proposal before checkout.

Fields:

- `id`: UUID primary key.
- `project_id`: FK to `projects`.
- `proposal_id`: FK to `proposals`.
- `currency`.
- `subtotal_cents`.
- `tax_cents`.
- `discount_cents`.
- `total_cents`.
- `pricing_version`.
- `status`: `draft`, `checkout_started`, `paid`, `expired`, `cancelled`.
- `created_at`, `expires_at`.

Rules:

- Checkout uses a snapshot, not live catalog prices.
- If the user changes proposal level, create a new snapshot.

### `kit_line_items`

Purpose: itemized checkout lines.

Fields:

- `id`: UUID primary key.
- `kit_price_snapshot_id`: FK to `kit_price_snapshots`.
- `product_id`: FK to `products`.
- `sku`.
- `name`.
- `device_type`.
- `quantity`.
- `unit_price_cents`.
- `subtotal_cents`.
- `metadata_json`.

Rules:

- Store display name and SKU snapshot on the line item.
- This enables accurate confirmation email even if product names change later.

### `checkout_sessions`

Purpose: payment provider session for the final kit price.

Fields:

- `id`: UUID primary key.
- `project_id`: FK to `projects`.
- `customer_id`: FK to `customers`.
- `property_id`: FK to `properties`.
- `kit_price_snapshot_id`: FK to `kit_price_snapshots`.
- `provider`: `stripe`, `mercado_pago`, `manual`.
- `provider_session_id`.
- `status`: `created`, `redirected`, `paid`, `failed`, `expired`, `cancelled`.
- `checkout_url`.
- `amount_cents`.
- `currency`.
- `created_at`, `updated_at`, `expires_at`.

Rules:

- A checkout session cannot be created without a valid price snapshot.
- Payment provider webhooks update this row.

### `orders`

Purpose: paid purchase record.

Fields:

- `id`: UUID primary key.
- `order_number`: unique human-readable identifier.
- `project_id`: FK to `projects`.
- `customer_id`: FK to `customers`.
- `property_id`: FK to `properties`.
- `proposal_id`: FK to `proposals`.
- `kit_price_snapshot_id`: FK to `kit_price_snapshots`.
- `checkout_session_id`: FK to `checkout_sessions`.
- `payment_provider`.
- `payment_provider_reference`.
- `payment_status`: `paid`, `refunded`, `chargeback`, `failed`.
- `fulfillment_status`: `new`, `sales_notified`, `contacted`, `scheduled`, `completed`, `cancelled`.
- `total_cents`.
- `currency`.
- `paid_at`.
- `created_at`, `updated_at`.

Rules:

- Orders are created only after confirmed successful payment.
- Sales/admin operates from `fulfillment_status`.

### `emails`

Purpose: transactional email audit trail.

Fields:

- `id`: UUID primary key.
- `project_id`: nullable FK to `projects`.
- `order_id`: nullable FK to `orders`.
- `customer_id`: nullable FK to `customers`.
- `kind`: `order_confirmation`, `checkout_link`, `sales_notification`, `processing_failure`, `resume_project`.
- `recipient_email`.
- `subject`.
- `provider`.
- `provider_message_id`.
- `status`: `queued`, `sent`, `failed`, `bounced`.
- `payload_json`.
- `error_message`.
- `created_at`, `sent_at`.

Rules:

- Paid order confirmation email must be created immediately after order creation.
- Failed order confirmation email must appear in sales/admin.

### `events`

Purpose: first-party product analytics and funnel debugging.

Fields:

- `id`: UUID primary key.
- `project_id`: nullable FK to `projects`.
- `customer_id`: nullable FK to `customers`.
- `session_id`: anonymous browser/session ID.
- `event_name`.
- `properties_json`.
- `created_at`.

Rules:

- Do not store raw payment details or sensitive file contents in events.
- Use events to measure funnel drop-off, not as business state.

## API Contract V1

Build the backend as an API that can serve the new React product, sales/admin tools, payment webhooks, and future integrations.

Default API conventions:

- Base path: `/api`.
- JSON for normal request/response bodies.
- Multipart upload only for floorplan files.
- UUIDs for resource identifiers.
- Auth optional for self-serve project creation.
- Auth required for sales/admin endpoints.
- Use provider-hosted checkout for payment details.

### Project Lifecycle

`POST /api/projects`

Purpose: create a new self-serve or sales-assisted planning project.

Request:

- `entry_context`: `self_serve` or `assisted_sales`.
- Optional `customer_id` for sales-assisted mode.
- Optional `property_id`.

Response:

- `project_id`.
- `status`.
- `current_step`.
- `anonymous_session_id` if self-serve.

`GET /api/projects/{project_id}`

Purpose: load project state and resume journey.

Response:

- Project status.
- Current step.
- Selected proposal.
- Available artifacts/previews.
- Checkout/order state if present.

`PATCH /api/projects/{project_id}/qualification`

Purpose: save soft qualification fields.

Request:

- `property_type`.
- `occupancy_type`.
- `objective`.
- `city_area`.

Response:

- Updated project.
- Updated property.

Rules:

- Does not require customer identity.
- Moves project status to `qualified`.

### Upload And Processing

`POST /api/projects/{project_id}/floorplan-uploads`

Purpose: upload floorplan file and create durable upload record.

Request:

- Multipart file.

Response:

- `floorplan_upload_id`.
- `validation_status`.
- `preview_url` if generated.

Rules:

- Store original file in object storage.
- Generate preview for images and PDFs.
- Reject unsupported file types before planner processing.

`POST /api/projects/{project_id}/planner-runs`

Purpose: start analysis for the active upload.

Request:

- `floorplan_upload_id`.

Response:

- `planner_run_id`.
- `status`: `queued`.

Rules:

- Creates `planner_runs` row.
- Enqueues or starts pipeline execution.
- Updates project status to `processing`.

`GET /api/planner-runs/{planner_run_id}`

Purpose: poll processing status.

Response:

- `status`.
- `phase`.
- `progress`.
- `error_code`.
- `error_message`.
- Review preview/artifact references when ready.

Rules:

- Frontend uses this for progress UI.
- Do not expose raw subprocess logs to customers.

### Review

`GET /api/projects/{project_id}/review`

Purpose: load generated review bundle and current review draft.

Response:

- Preview URLs.
- Detected structure summary.
- Current markers.
- Current corrections.
- Validation summary.

`PATCH /api/projects/{project_id}/review`

Purpose: autosave review draft.

Request:

- `main_entry_json`.
- `electric_board_json`.
- `struct_patch_json`.

Response:

- Updated validation summary.
- Whether review can be approved.

`POST /api/projects/{project_id}/review/approve`

Purpose: approve review and create immutable approved review snapshot.

Request:

- Final markers and corrections.

Response:

- `review_id`.
- `status`: `approved`.
- Generated approved artifact references.

Rules:

- Cannot approve if validation has blocking errors.
- Moves project status to `approved`.

### Risk And Proposals

`POST /api/projects/{project_id}/risk`

Purpose: generate or fetch risk diagnosis.

Response:

- Risk summary.
- Risk overlay URL.
- Artifact IDs.

Rules:

- Requires approved review.
- Moves project status to `diagnosed`.

`POST /api/projects/{project_id}/proposals`

Purpose: generate package proposals.

Request:

- Optional `security_levels`: defaults to `basic`, `recommended`, `maximum`.

Response:

- Proposal IDs by level.
- Status for each level.

Rules:

- Requires approved review.
- Can generate all levels upfront or lazily.

`GET /api/projects/{project_id}/proposals`

Purpose: list ready proposals and display package comparison.

Response:

- Proposal summaries.
- Device counts.
- Overlay URLs.
- Recommended/default level.

`POST /api/projects/{project_id}/proposal-selection`

Purpose: select package level before pricing.

Request:

- `proposal_id`.

Response:

- Updated project.

Rules:

- Moves selected proposal onto project.

### Pricing

`POST /api/projects/{project_id}/kit-price-snapshots`

Purpose: calculate final kit price from selected proposal and active price catalog.

Request:

- `proposal_id`.
- Optional `currency`.

Response:

- `kit_price_snapshot_id`.
- Itemized line items.
- Subtotal.
- Tax.
- Discount.
- Total.
- Expiration timestamp.

Rules:

- Requires active product mapping for every planner device type.
- Price snapshot must be immutable.
- If catalog mapping is missing, return a clear non-checkoutable error.

`GET /api/kit-price-snapshots/{snapshot_id}`

Purpose: load final kit price for checkout page.

Response:

- Snapshot status.
- Itemized line items.
- Total.
- Selected proposal summary.

### Checkout And Orders

`POST /api/checkout-sessions`

Purpose: create provider checkout for final kit price.

Request:

- `project_id`.
- `kit_price_snapshot_id`.
- Customer fields: full name, email, phone.
- Property service address.

Response:

- `checkout_session_id`.
- `checkout_url`.
- `provider`.

Rules:

- Creates/updates customer and property records.
- Moves project status to `checkout_started`.
- Uses provider-hosted payment page where possible.

`POST /api/webhooks/payments/{provider}`

Purpose: receive payment provider events.

Behavior:

- Verify provider signature.
- Update checkout session status.
- Create order on confirmed payment.
- Mark kit price snapshot `paid`.
- Mark project `paid`.
- Queue confirmation email.
- Notify sales/admin.

Rules:

- This endpoint is the source of truth for paid order creation.
- Frontend success redirect is not enough to create an order.

`GET /api/orders/{order_id}`

Purpose: load confirmation screen/order details.

Response:

- Order number.
- Payment status.
- Fulfillment status.
- Customer summary.
- Property address.
- Selected package.
- Itemized kit.
- Total paid.
- Confirmation email status.

### Email

`POST /api/orders/{order_id}/emails/order-confirmation`

Purpose: resend or manually trigger confirmation email.

Rules:

- Admin/sales only after the first automatic attempt.
- Creates an `emails` row for each attempt.

`GET /api/orders/{order_id}/emails`

Purpose: inspect email delivery status.

Rules:

- Admin/sales only.

### Events

`POST /api/events`

Purpose: collect first-party funnel events.

Request:

- `project_id`: optional.
- `session_id`.
- `event_name`.
- `properties`.

Rules:

- Never block user journey if event ingestion fails.
- Do not log raw payment info, file bytes, or sensitive floorplan content.

### Sales/Admin

`GET /api/admin/projects`

Purpose: list projects for sales/admin.

Filters:

- Status.
- Entry context.
- Created date.
- Payment state.
- Fulfillment state.

`GET /api/admin/orders`

Purpose: list paid orders needing follow-up.

Filters:

- Fulfillment status.
- Confirmation email status.
- Sales owner.

`PATCH /api/admin/orders/{order_id}/fulfillment`

Purpose: update operational status.

Request:

- `fulfillment_status`.
- Optional note.

Rules:

- Admin/sales only.
- Changes should be auditable.

## Provider Adapter Strategy

Payment and email should be provider-agnostic in v1. The product flow must not depend on Stripe, Mercado Pago, Resend, SendGrid, or SMTP directly.

### Payment Adapter

Internal interface:

- `create_checkout_session(order_context) -> CheckoutSessionResult`
- `verify_webhook(headers, raw_body) -> VerifiedPaymentEvent`
- `map_event_to_checkout_status(event) -> CheckoutStatusUpdate`
- `get_provider_name() -> str`

Checkout session result:

- `provider`.
- `provider_session_id`.
- `checkout_url`.
- `amount_cents`.
- `currency`.
- `expires_at`.
- Raw provider metadata for audit/debug only.

Verified payment event:

- `provider`.
- `event_id`.
- `event_type`.
- `provider_session_id`.
- `payment_reference`.
- `status`: `paid`, `failed`, `expired`, `cancelled`, `refunded`, `unknown`.
- `amount_cents`.
- `currency`.
- `occurred_at`.
- Raw event payload stored only if safe and necessary.

Rules:

- Business logic never calls provider SDKs directly.
- Only the payment adapter knows provider-specific signatures and payloads.
- Paid order creation depends on verified webhook events, not frontend redirects.
- Provider-specific errors are mapped to internal error codes.
- Add one real provider later by implementing the adapter, not rewriting checkout.

### Email Adapter

Internal interface:

- `send_email(message) -> EmailSendResult`
- `get_provider_name() -> str`

Email message:

- `to`.
- `subject`.
- `template_key`.
- `template_data`.
- Optional `reply_to`.
- Optional attachments or linked artifacts.

Email send result:

- `provider`.
- `provider_message_id`.
- `status`: `sent`, `queued`, `failed`.
- `error_message`.

Rules:

- Product code creates typed email intents: `order_confirmation`, `checkout_link`, `sales_notification`.
- Adapter handles provider-specific API calls.
- Email payload snapshots are stored in `emails.payload_json`.
- Confirmation email failure must not roll back a paid order, but it must be visible to sales/admin.

## Checkout, Payment, And Email Flow

### Happy Path

```mermaid
flowchart TD
  Price[Create Kit Price Snapshot] --> CheckoutRequest[Submit Checkout Details]
  CheckoutRequest --> CheckoutSession[Create Checkout Session]
  CheckoutSession --> ProviderPage[Provider Hosted Payment]
  ProviderPage --> Webhook[Verified Payment Webhook]
  Webhook --> Order[Create Paid Order]
  Order --> Email[Queue Confirmation Email]
  Email --> Sales[Create Sales Handoff]
  Sales --> Confirmation[Show Confirmation Screen]
```

Step details:

1. User selects a proposal package.
2. Backend creates `kit_price_snapshots` and `kit_line_items`.
3. User reviews final price.
4. User submits checkout identity and service address.
5. Backend creates or updates `customers` and `properties`.
6. Backend calls payment adapter to create provider checkout session.
7. Backend stores `checkout_sessions` with provider session ID and checkout URL.
8. Frontend redirects user to provider-hosted payment page.
9. Payment provider sends webhook.
10. Backend verifies webhook through payment adapter.
11. Backend marks `checkout_sessions.status = paid`.
12. Backend creates `orders`.
13. Backend marks project `paid`.
14. Backend creates `emails` row for order confirmation.
15. Email adapter sends confirmation email.
16. Backend creates sales/admin follow-up visibility.
17. Frontend confirmation screen shows order details and email status.

### Checkout Session States

Internal states:

- `created`: session exists but user has not left for payment page.
- `redirected`: frontend redirected user to provider checkout.
- `paid`: verified payment success received.
- `failed`: provider reports failed payment.
- `expired`: session expired before payment.
- `cancelled`: user or provider cancelled.

State rules:

- `created -> redirected` when frontend receives/uses checkout URL.
- `created -> expired` when expiration passes.
- `redirected -> paid` only from verified webhook.
- `redirected -> failed` from verified failed payment event.
- `redirected -> cancelled` from verified cancellation or explicit provider return if supported.
- `paid` is terminal unless refund/chargeback support is added.

### Order Creation Rules

Create `orders` only when:

- Payment webhook signature is valid.
- Provider session maps to an existing `checkout_session`.
- Amount and currency match `kit_price_snapshots.total_cents` and currency.
- Checkout session is not already paid.
- Kit price snapshot is still valid or provider session was created before expiration.

Idempotency:

- Payment webhook handling must be idempotent.
- Store provider event IDs if available.
- Repeated paid webhook must not create duplicate orders.
- `order_number` must be unique and generated server-side.

Failure handling:

- If webhook is valid but amount mismatch occurs, mark checkout as `failed` or `requires_review` if that status is added later.
- If order creation succeeds but email fails, keep order paid and surface email failure.
- If sales notification fails, keep order paid and surface notification failure.

### Confirmation Email Flow

Trigger:

- Immediately after successful paid order creation.

Email kind:

- `order_confirmation`.

Required template data:

- `order_number`.
- `customer_full_name`.
- `selected_security_level`.
- `property_address`.
- `currency`.
- `total_paid`.
- `line_items`: device name, quantity, unit price, subtotal.
- `proposal_summary`.
- `next_steps`.
- `support_contact`.

Email status behavior:

- Create `emails` row with `queued`.
- Call email adapter.
- Update status to `sent` or `failed`.
- If failed, store `error_message`.
- Admin/sales must see failed confirmation emails.
- Allow manual resend from admin endpoint.

Default customer email copy direction:

- Clear and calm.
- Confirm payment.
- Explain what was purchased.
- Explain that installation/service coordination comes next.
- Avoid technical planner details.
- Include support contact.

### Sales Notification Flow

Trigger:

- After paid order creation, independent from customer confirmation email.

Purpose:

- Make paid orders visible to the business immediately.

Delivery options:

- Internal admin dashboard only in the first version.
- Later: sales notification email, CRM webhook, Slack/WhatsApp alert, or task assignment.

Minimum sales/admin data:

- Order number.
- Customer name, email, phone.
- Property address.
- Selected package.
- Total paid.
- Floorplan/proposal links.
- Confirmation email status.
- Fulfillment status.

### Frontend Redirect Outcomes

The frontend may receive success/cancel return URLs from the provider, but these are not trusted as proof of payment.

Success return:

- Show “Confirming payment” while backend checks order status.
- Poll `GET /api/projects/{project_id}` or `GET /api/orders/{order_id}` if known.
- Show confirmation only after backend has paid order.

Cancel return:

- Show checkout not completed.
- Keep project and price snapshot available if still valid.
- Let user retry checkout.

Unknown/pending:

- Show pending payment state.
- Ask user not to retry immediately if provider payment may still complete.
- Poll checkout status.

### Checkout Failure Cases

Price snapshot expired:

- Create a new price snapshot from the selected proposal.
- Show user updated price if changed.

Missing product mapping:

- Block checkout.
- Show user a friendly “We need to review this kit before checkout” message.
- Create sales/admin task to fix catalog mapping.

Payment provider unavailable:

- Keep project in `priced`.
- Show retry option.
- Track `checkout_provider_unavailable`.

Email provider unavailable:

- Do not block paid order.
- Mark confirmation email failed.
- Surface in admin/sales.

Customer abandons checkout:

- Keep checkout session with `created` or `redirected`.
- Track abandonment event.
- Future option: send resume checkout email only if customer email was captured and consent allows it.

### Environment Variables

Provider-agnostic environment variables:

- `PAYMENT_PROVIDER`: selected adapter key.
- `PAYMENT_WEBHOOK_SECRET`: provider webhook verification secret.
- `PAYMENT_SUCCESS_URL`: frontend success return URL.
- `PAYMENT_CANCEL_URL`: frontend cancel return URL.
- `EMAIL_PROVIDER`: selected adapter key.
- `EMAIL_FROM_ADDRESS`.
- `EMAIL_REPLY_TO`.

Provider-specific variables should be prefixed:

- `STRIPE_*` for Stripe.
- `MERCADO_PAGO_*` for Mercado Pago.
- `RESEND_*` for Resend.
- `SENDGRID_*` for SendGrid.
- `SMTP_*` for SMTP.

## Monorepo Architecture

Decision: the new product should live in one repository.

Locked technical defaults:

- Frontend: Next.js with React and TypeScript.
- Backend: FastAPI.
- Database ORM: SQLAlchemy.
- Database migrations: Alembic.
- Database: Postgres.

Keep the current repo as the source of truth and evolve it into a monorepo. Do not split frontend, backend, and planner into separate repos at this stage.

Target structure:

```text
floorplan2/
  apps/
    web/
      # React/Next frontend
    api/
      # FastAPI backend
    streamlit_mvp/
      # optional wrapper/legacy entrypoint during transition
  packages/
    planner/
      # extracted reusable Python planner/pipeline package
    shared/
      # shared schemas/contracts if useful later
  vendor/
    acala_engine/
      # existing vendored planner engine dependency
  docs/
    PROFESSIONAL_PRODUCT_REBUILD_PLAN.md
    architecture/
    product/
    api/
  tests/
    planner/
    api/
    e2e/
  scripts/
    dev_api.sh
    dev_web.sh
    run_planner_fixture.py
```

Practical transition structure:

- Keep existing `src/` working until the new backend can call the planner reliably.
- Introduce `apps/api/` and `apps/web/` without deleting Streamlit.
- Move code into `packages/planner/` only after tests prove behavior is preserved.
- Treat Streamlit as a debug/internal UI during migration, not the future customer product.

## Planner Extraction Strategy

Goal: preserve the working Python planner and pipeline while removing Streamlit as the orchestration layer.

Current useful boundaries:

- `src/services/floorplan_processing_service.py`: upload-to-analysis service.
- `src/services/review_service.py`: review approval and validation.
- `src/services/risk_service.py`: risk overlay.
- `src/services/proposal_service.py`: proposal generation.
- `src/services/kit_service.py`: kit summary.
- `src/infrastructure/pipeline_runner.py`: pipeline execution.
- `src/services/workspace_service.py`: local artifact layout.
- `vendor/acala_engine/`: planning engine.

Extraction target:

- `packages/planner/floorplan_processing.py`
- `packages/planner/review.py`
- `packages/planner/risk.py`
- `packages/planner/proposal.py`
- `packages/planner/kit.py`
- `packages/planner/artifacts.py`
- `packages/planner/workspaces.py`
- `packages/planner/contracts.py`

Refactor rules:

- First wrap, then move.
- Do not rewrite planner logic while creating API.
- Keep artifact contracts stable: review bundle, approved review, proposal JSON, overlay images.
- Remove direct Streamlit dependencies from reusable services.
- Keep file-based workspace support for local/dev and tests.
- Add object-storage abstraction after API is stable.

Backend-safe planner interface:

- `create_workspace(project_id, run_id)`.
- `save_upload(workspace, filename, bytes)`.
- `run_floorplan_processing(workspace, upload_path, progress_callback)`.
- `build_review_validation(review_bundle, corrections, markers)`.
- `approve_review(review_bundle, corrections, markers)`.
- `build_risk(review_bundle, approved_review)`.
- `generate_proposal(review_bundle, approved_review, security_level)`.
- `build_kit(proposal)`.

Progress reporting:

- Current Streamlit progress callback becomes a backend progress callback.
- Backend persists progress to `planner_runs`.
- Frontend polls `GET /api/planner-runs/{id}`.

Artifact storage transition:

Phase A:

- Keep local filesystem workspaces.
- DB stores local artifact paths in dev.

Phase B:

- Add artifact storage interface.
- Support local storage and S3-compatible storage behind same interface.

Phase C:

- Production uses object storage.
- Local/test can still use filesystem.

## Backend App Architecture

`apps/api/` should be a FastAPI app organized by product domains.

Suggested structure:

```text
apps/api/
  app/
    main.py
    config.py
    db/
      session.py
      models.py
      migrations/
    routers/
      projects.py
      uploads.py
      planner_runs.py
      reviews.py
      proposals.py
      pricing.py
      checkout.py
      orders.py
      events.py
      admin.py
      webhooks.py
    services/
      project_service.py
      upload_service.py
      planner_orchestrator.py
      pricing_service.py
      checkout_service.py
      order_service.py
      email_service.py
      event_service.py
    adapters/
      storage/
      payments/
      email/
    schemas/
      projects.py
      reviews.py
      proposals.py
      checkout.py
      orders.py
```

Backend principles:

- Routers should be thin.
- Services own business workflow.
- Adapters own external providers.
- Database models should not leak into frontend responses directly.
- Planner package should not know about FastAPI.

## Frontend App Architecture

`apps/web/` should be the customer-facing product.

Suggested structure:

```text
apps/web/
  app/
    page.tsx
    plan/
      [projectId]/
        page.tsx
    checkout/
      [checkoutSessionId]/
        page.tsx
    confirmation/
      [orderId]/
        page.tsx
    admin/
      page.tsx
  components/
    journey/
    floorplan/
    proposal/
    checkout/
    ui/
  lib/
    api-client.ts
    analytics.ts
    format-money.ts
  styles/
```

Customer journey can be one routed experience:

- `/` landing.
- `/plan/{projectId}` wizard/resume flow.
- `/checkout/{checkoutSessionId}` if using custom checkout shell before provider redirect.
- `/confirmation/{orderId}` post-payment confirmation.

Admin can start simple:

- `/admin/orders`
- `/admin/projects`

Frontend principles:

- One primary CTA per screen.
- Never expose raw planner terms to customers.
- Keep advanced/technical details in drawers.
- Use typed API client.
- All money displayed from backend price snapshots.

## Technical Structure Detail

### Backend Dependencies

Core dependencies:

- `fastapi`: API framework.
- `uvicorn`: ASGI server for local/dev.
- `sqlalchemy`: ORM and SQL expression layer.
- `alembic`: database migrations.
- `psycopg`: Postgres driver.
- `pydantic`: request/response schemas and settings models.
- `python-multipart`: file upload handling.
- `pytest`: backend tests.
- `httpx`: API test client.

Optional once needed:

- `ruff`: lint/format.
- `mypy`: static typing.
- `structlog` or standard logging setup.
- Background worker dependency only when async processing is implemented.

### SQLAlchemy Model Structure

Use explicit SQLAlchemy models and separate Pydantic schemas.

Reason:

- Database models represent persistence.
- API schemas represent frontend contracts.
- This prevents accidental leaking of internal columns and keeps migrations explicit.

Suggested model files:

```text
apps/api/app/db/
  base.py
  session.py
  models/
    __init__.py
    users.py
    customers.py
    properties.py
    projects.py
    uploads.py
    planner_runs.py
    artifacts.py
    reviews.py
    proposals.py
    catalog.py
    pricing.py
    checkout.py
    orders.py
    emails.py
    events.py
```

Model rules:

- Use UUID primary keys.
- Use timezone-aware timestamps.
- Use integer cents for money.
- Use JSONB for flexible planner payloads.
- Add indexes for project status, order status, checkout provider session ID, customer email, and event created time.
- Keep provider raw payloads limited and intentional.

### Alembic Structure

Suggested migration layout:

```text
apps/api/
  alembic.ini
  alembic/
    env.py
    versions/
```

Migration rules:

- Every schema change gets a migration.
- Migrations should be reviewed before implementation.
- Seed/demo data should not live in migrations unless it is required baseline catalog data.
- Product catalog seeds can be separate scripts so prices can change outside schema migrations.

Initial migration scope:

- Create foundational tables needed for Phase 1 and early Phase 3:
  - `users`
  - `customers`
  - `properties`
  - `projects`
  - `events`
- Add the rest in later migrations by phase, unless implementation prefers one complete schema migration.

Conservative recommendation:

- Split migrations by phase to keep implementation reviewable.

### Backend Schema Structure

Use Pydantic schemas per domain.

Suggested files:

```text
apps/api/app/schemas/
  common.py
  projects.py
  uploads.py
  planner_runs.py
  reviews.py
  proposals.py
  pricing.py
  checkout.py
  orders.py
  emails.py
  events.py
  admin.py
```

Schema rules:

- Response schemas should be frontend-friendly.
- Do not expose internal storage paths if signed URLs are needed later.
- Money fields should include both cents and formatted display only if formatting is backend-owned.
- Enum values should match product language, not planner internals, unless explicitly mapped.

### Backend Config Strategy

Use one settings module for all backend config.

Suggested environment groups:

- App:
  - `APP_ENV`
  - `API_HOST`
  - `API_PORT`
  - `CORS_ORIGINS`
- Database:
  - `DATABASE_URL`
- Storage:
  - `STORAGE_PROVIDER`
  - `LOCAL_STORAGE_ROOT`
  - future `S3_*`
- Planner:
  - `ROBOFLOW_API_KEY`
  - `APP_WORKSPACES_ROOT`
- Payment:
  - `PAYMENT_PROVIDER`
  - `PAYMENT_SUCCESS_URL`
  - `PAYMENT_CANCEL_URL`
  - provider-specific variables later.
- Email:
  - `EMAIL_PROVIDER`
  - `EMAIL_FROM_ADDRESS`
  - `EMAIL_REPLY_TO`
  - provider-specific variables later.

Config rules:

- Do not read `.env` directly across random modules.
- API config reads environment once through settings.
- Existing Streamlit `.env` behavior can remain until migration reaches planner extraction.

### API Service Layer

Services should own workflows, not routers.

Core services:

- `ProjectService`: project lifecycle and status transitions.
- `UploadService`: upload validation and storage.
- `PlannerOrchestrator`: calls planner package and writes planner/artifact state.
- `ReviewService`: API-level review persistence and validation orchestration.
- `ProposalWorkflowService`: risk/proposal orchestration.
- `PricingService`: product mapping and price snapshots.
- `CheckoutService`: checkout session creation.
- `OrderService`: idempotent paid order creation.
- `EmailService`: email intent creation and adapter calls.
- `EventService`: first-party event ingestion.

Service rules:

- Services receive DB session explicitly.
- Services return typed objects or schemas.
- Services enforce state transition rules.
- Services should be testable without running the web server.

### Adapter Layer

Adapters isolate external systems.

Storage adapters:

- `LocalStorageAdapter`.
- Future `S3StorageAdapter`.

Payment adapters:

- `ManualPaymentAdapter` or `TestPaymentAdapter` first.
- Future `StripePaymentAdapter`.
- Future `MercadoPagoPaymentAdapter`.

Email adapters:

- `LoggingEmailAdapter` first.
- Future `ResendEmailAdapter`.
- Future `SendGridEmailAdapter`.
- Future `SmtpEmailAdapter`.

Adapter rules:

- Provider-specific SDKs never leak into services.
- Adapter errors are mapped to internal error types.
- Tests can use fake adapters.

### Planner Package Structure

The planner package should become importable by both API and future internal tools.

Suggested structure:

```text
packages/planner/
  pyproject.toml
  planner/
    __init__.py
    contracts.py
    workspaces.py
    artifacts.py
    processing.py
    review.py
    risk.py
    proposal.py
    kit.py
    errors.py
```

Planner rules:

- No Streamlit imports.
- No FastAPI imports.
- No database imports.
- File/object storage details passed in through abstractions or paths.
- Keep core planner deterministic where possible.

### Frontend Technical Structure

Next.js app structure:

```text
apps/web/
  package.json
  next.config.ts
  tsconfig.json
  app/
    page.tsx
    plan/[projectId]/page.tsx
    confirmation/[orderId]/page.tsx
    admin/orders/page.tsx
  components/
    ui/
    journey/
    upload/
    review/
    proposal/
    checkout/
    admin/
  lib/
    api-client.ts
    events.ts
    money.ts
    routes.ts
  types/
    api.ts
```

Frontend rules:

- API client is the only place that knows endpoint URLs.
- UI components do not call `fetch` directly unless intentionally simple.
- Customer-facing strings should be centralized enough to translate later.
- Do not duplicate price calculation.
- Do not duplicate planner validation rules.

### Local Development Commands

Target commands:

- Start API: `uvicorn app.main:app --reload` from `apps/api`.
- Run API tests: `pytest apps/api`.
- Run migrations: `alembic upgrade head` from `apps/api`.
- Start frontend: `npm run dev` from `apps/web`.
- Run existing Streamlit MVP: keep current README command unchanged until migration updates docs.

Future convenience scripts:

- `scripts/dev_api.sh`
- `scripts/dev_web.sh`
- `scripts/test_api.sh`
- `scripts/migrate_api.sh`

### Test Layout

Suggested test structure:

```text
tests/
  planner/
  api/
    test_health.py
    test_projects.py
    test_uploads.py
    test_pricing.py
    test_checkout_webhooks.py
  e2e/
```

Test rules:

- Unit test services directly.
- API tests use test database.
- Webhook tests must verify idempotency.
- Pricing tests must verify exact cents.
- Planner tests must protect current behavior before moving code.

### Streamlit Coexistence

The current Streamlit app remains during migration.

Rules:

- Do not delete `src/app.py` during early phases.
- Do not break existing `streamlit run src/app.py` flow.
- Streamlit can remain a debug/internal tool.
- Customer-facing investment moves to `apps/web`.
- Shared planner logic should eventually move out of Streamlit-specific controller flow.

Migration endpoint:

- Once `apps/web` covers the complete customer journey and admin can manage paid orders, Streamlit is no longer the customer product.
- It may remain as an internal diagnostics app or be retired later.

## Migration Sequence

### Phase 0: Planning Freeze

Deliverables:

- Product journey approved.
- DB schema approved.
- API contract approved.
- Checkout/email adapter strategy approved.
- Monorepo architecture approved.

Exit gate:

- No major product ambiguity that changes the first implementation architecture.

Do not start coding this phase until:

- The team accepts that the product is full kit checkout, not diagnostic payment or deposit.
- The product stays in one repo.
- The existing Streamlit MVP remains available during migration.

### Phase 1: Backend Skeleton

Purpose:

- Create the production backend foundation without touching planner logic yet.

Deliverables:

- `apps/api` FastAPI app.
- Config/env management.
- Postgres connection.
- Migration tooling.
- Initial DB models.
- Health endpoint.

Detailed tasks:

- Create `apps/api` package.
- Add FastAPI app entrypoint.
- Add settings/config module.
- Add database connection module.
- Add migration tooling.
- Create first migration for core tables.
- Add `/health` endpoint.
- Add basic API test setup.

Dependencies:

- Python backend dependencies.
- Local Postgres or Docker Postgres.
- Environment variable conventions.

Exit gate:

- API starts locally.
- DB migrations run.
- Basic test suite passes.

Do not do yet:

- Do not move planner code.
- Do not build frontend.
- Do not integrate real payment/email providers.
- Do not change Streamlit behavior.

### Phase 2: Planner Package Boundary

Purpose:

- Make the existing Python planner callable without Streamlit.

Deliverables:

- Backend-safe wrapper around current planner flow.
- No Streamlit dependency in planner service boundary.
- Local workspace still supported.
- Regression fixture proving same proposal output shape.

Detailed tasks:

- Identify Streamlit-only code in current controller/screen flow.
- Create planner-facing service wrapper.
- Define request/response dataclasses or Pydantic schemas for planner operations.
- Keep local workspace artifact output.
- Add tests that run planner flow from Python, not Streamlit.
- Add adapter between API project/run IDs and planner workspace IDs.

Dependencies:

- Phase 1 backend test setup.
- Existing pipeline and `vendor/acala_engine`.

Exit gate:

- API can run upload-to-proposal flow from a test or script without Streamlit.

Do not do yet:

- Do not rewrite detection/planner algorithms.
- Do not switch artifacts to object storage yet.
- Do not optimize UI.

### Phase 3: Project And Upload APIs

Purpose:

- Persist the start of the customer journey and create durable upload/process records.

Deliverables:

- Project creation.
- Soft qualification save.
- Floorplan upload.
- Planner run creation/status.
- Artifact records.

Detailed tasks:

- Implement project creation endpoint.
- Implement qualification endpoint.
- Implement upload endpoint.
- Validate file type and size.
- Store uploaded file in local storage adapter.
- Create `floorplan_uploads` row.
- Create `planner_runs` row.
- Persist processing phase/status.
- Link generated artifacts to DB.

Dependencies:

- Phase 1 DB schema.
- Phase 2 planner wrapper.
- Local storage adapter.

Exit gate:

- A file can be uploaded through API and processing status can be polled.

Do not do yet:

- Do not build checkout.
- Do not build product catalog.
- Do not require customer identity before upload.

### Phase 4: Review, Risk, Proposal APIs

Purpose:

- Recreate the current MVP value path through API endpoints.

Deliverables:

- Review load/autosave/approve.
- Risk generation.
- Proposal generation/list/select.

Detailed tasks:

- Implement review load endpoint.
- Implement review autosave endpoint.
- Implement review approval endpoint.
- Persist approved review snapshot.
- Implement risk generation endpoint.
- Implement proposal generation endpoint.
- Implement proposal listing endpoint.
- Implement selected proposal endpoint.
- Store risk/proposal artifacts.

Dependencies:

- Phase 2 planner wrapper.
- Phase 3 artifacts and project state.

Exit gate:

- API can produce the same risk/proposal assets that Streamlit currently displays.

Do not do yet:

- Do not expose technical warnings in customer API responses by default.
- Do not calculate final price yet.
- Do not delete Streamlit proposal flow.

### Phase 5: Pricing And Catalog

Purpose:

- Convert generated technical device recommendations into sellable kit prices.

Deliverables:

- Products table.
- Price catalog table.
- Device type to SKU mapping.
- Kit price snapshot creation.
- Line item calculation.

Detailed tasks:

- Create seed products for planner device types.
- Create seed price catalog items.
- Implement device type to product mapping.
- Implement price snapshot service.
- Implement line item calculation.
- Implement pricing endpoint.
- Add missing product mapping error.
- Add tests for all security levels.

Dependencies:

- Phase 4 proposal data.
- Commercial decision: hardware kit only unless changed.

Exit gate:

- Selected proposal can produce an itemized final kit price.

Do not do yet:

- Do not support discounts unless required.
- Do not support installation pricing unless explicitly added.
- Do not let frontend calculate money.

### Phase 6: Checkout, Orders, Email

Purpose:

- Complete the money flow with provider-agnostic adapters.

Deliverables:

- Payment adapter interface.
- Stub/manual adapter for local testing.
- Checkout session creation.
- Webhook handling.
- Order creation.
- Email adapter interface.
- Confirmation email creation/send flow.

Detailed tasks:

- Implement payment adapter protocol/interface.
- Implement local/manual test payment adapter.
- Implement checkout session endpoint.
- Implement payment webhook endpoint.
- Implement webhook verification path for adapter.
- Implement idempotent order creation.
- Implement email adapter protocol/interface.
- Implement local/logging email adapter.
- Implement confirmation email creation.
- Implement email resend endpoint for admin.
- Add tests for repeated webhooks.

Dependencies:

- Phase 5 price snapshots.
- Customer/property capture at checkout.

Exit gate:

- Test payment event creates a paid order and confirmation email record.

Do not do yet:

- Do not integrate real provider until local adapter flow passes.
- Do not create order from frontend redirect alone.
- Do not store payment card data.

### Phase 7: Frontend Customer Journey

Purpose:

- Build the professional customer product over the API.

Deliverables:

- Landing.
- Qualification.
- Upload.
- Analysis progress.
- Guided review.
- Risk story.
- Proposal comparison.
- Final kit price.
- Checkout.
- Confirmation.

Detailed tasks:

- Create `apps/web`.
- Create API client.
- Create design system primitives.
- Build landing page.
- Build plan/wizard route.
- Build upload component.
- Build processing status UI.
- Build guided review UI.
- Build risk story UI.
- Build proposal comparison UI.
- Build final kit price UI.
- Build checkout handoff UI.
- Build confirmation UI.
- Add frontend event tracking calls.

Dependencies:

- API endpoints through Phase 6.
- Product copy and visual direction.

Exit gate:

- End-to-end self-serve flow works in local/dev.

Do not do yet:

- Do not overbuild animations before flow works.
- Do not duplicate business rules in frontend.
- Do not calculate prices in frontend.

### Phase 8: Sales/Admin

Purpose:

- Give the business visibility and control over paid orders and assisted projects.

Deliverables:

- Orders list.
- Project list.
- Order detail.
- Fulfillment status update.
- Email resend.

Detailed tasks:

- Add admin authentication requirement.
- Build admin orders list.
- Build admin order detail.
- Build admin project list.
- Show confirmation email status.
- Add resend confirmation email action.
- Add fulfillment status updates.
- Add sales-assisted checkout link view.

Dependencies:

- Phase 6 orders/emails.
- Phase 7 frontend app shell.

Exit gate:

- Sales can see and manage paid orders without engineering.

Do not do yet:

- Do not build a full CRM.
- Do not add complex sales automation before manual workflow is validated.

### Phase 9: Production Hardening

Purpose:

- Make the product safe enough for a real customer pilot.

Deliverables:

- Object storage.
- Real payment provider adapter.
- Real email provider adapter.
- Auth for admin.
- Basic monitoring/logging.
- Backup/retention rules.

Detailed tasks:

- Add object storage adapter.
- Move production artifact writes to object storage.
- Add selected real payment adapter.
- Add selected real email adapter.
- Add admin auth.
- Add structured logs.
- Add basic error reporting.
- Add database backup strategy.
- Add artifact retention policy.
- Add privacy/data handling copy.

Dependencies:

- Full local end-to-end flow.
- Provider choice.
- Deployment target.

Exit gate:

- Real customer pilot can run safely.

Do not do yet:

- Do not scale infrastructure before pilot proves demand.
- Do not add microservices.
- Do not split repos.

## Phase Order Rules

- Phase 1 must happen before any new frontend work.
- Phase 2 must happen before real API planner endpoints.
- Phase 5 must happen before checkout.
- Phase 6 must happen before final confirmation flow.
- Phase 8 can start after Phase 6, but only needs a minimal UI first.
- Phase 9 waits until local end-to-end is proven.

If a phase exposes a blocker, stop and fix the blocker in that layer before moving forward. Do not compensate with frontend hacks.

## First Implementation Sprint

The first coding sprint should only cover Phase 1.

Sprint goal:

- Establish `apps/api` with FastAPI, config, database connection, migrations, and health/test scaffolding.

Sprint deliverables:

- `apps/api` directory.
- Backend dependency setup.
- FastAPI app.
- `/health` endpoint.
- DB connection settings.
- Migration tool configured.
- Initial migration with foundational tables or migration placeholder if schema is intentionally split.
- API test runner.

Sprint acceptance:

- `apps/api` starts locally.
- `/health` returns OK.
- Tests run from the repo.
- Migration command runs against local DB.
- Existing Streamlit MVP still works or is untouched.

Out of scope for first sprint:

- React frontend.
- Planner extraction.
- Payment.
- Email.
- Product catalog.
- Object storage.

## Phase 1 Implementation Checklist

Purpose: create the backend foundation cleanly, without touching the existing Streamlit MVP or planner behavior.

### Step 1: Create API App Skeleton

Create:

```text
apps/api/
  app/
    __init__.py
    main.py
    config.py
  tests/
    __init__.py
    test_health.py
```

`main.py` responsibilities:

- Create FastAPI app.
- Register health route.
- Register CORS middleware if needed.
- Keep startup side effects minimal.

`config.py` responsibilities:

- Define environment-based settings.
- Read database URL.
- Read app env.
- Read CORS origins.
- Do not read planner/payment/email settings yet unless needed for boot.

Acceptance:

- API app imports successfully.
- `/health` can be tested without a database.

### Step 2: Add Backend Dependency Definition

Add a backend dependency file for `apps/api`.

Preferred simple first option:

```text
apps/api/requirements.txt
```

Initial dependencies:

- `fastapi`
- `uvicorn`
- `sqlalchemy`
- `alembic`
- `psycopg`
- `pydantic`
- `pydantic-settings`
- `python-multipart`
- `pytest`
- `httpx`

Rules:

- Keep dependencies minimal.
- Do not add payment/email SDKs yet.
- Do not add frontend dependencies in Phase 1.

Acceptance:

- Dependencies install in local virtualenv.
- Existing root `requirements.txt` is not broken.

### Step 3: Add Database Module

Create:

```text
apps/api/app/db/
  __init__.py
  base.py
  session.py
  models/
    __init__.py
```

`base.py` responsibilities:

- Define SQLAlchemy declarative base.
- Optionally define shared timestamp mixin and UUID helpers.

`session.py` responsibilities:

- Create SQLAlchemy engine from `DATABASE_URL`.
- Create session factory.
- Provide FastAPI dependency for DB sessions.

Rules:

- Keep async vs sync decision simple for Phase 1.
- Recommended default: sync SQLAlchemy first, unless there is a strong reason for async.
- Use Postgres-compatible types from the beginning.

Acceptance:

- DB module imports without creating tables automatically.
- Session dependency can be unit-tested with test database config later.

### Step 4: Add Foundational SQLAlchemy Models

Create first model files:

```text
apps/api/app/db/models/users.py
apps/api/app/db/models/customers.py
apps/api/app/db/models/properties.py
apps/api/app/db/models/projects.py
apps/api/app/db/models/events.py
```

Phase 1 fields should be enough to support project creation and early funnel events.

Model implementation rules:

- UUID primary keys.
- `created_at` and `updated_at` where appropriate.
- Enums can be implemented as strings first if that keeps migrations simpler.
- Avoid overbuilding relationships if they slow the first migration.
- Keep nullable fields where self-serve anonymous flow needs them.

Acceptance:

- Models import in Alembic metadata.
- Migration autogeneration can detect tables.

### Step 5: Configure Alembic

Create:

```text
apps/api/
  alembic.ini
  alembic/
    env.py
    versions/
```

Alembic requirements:

- Reads `DATABASE_URL` from backend settings/environment.
- Imports SQLAlchemy metadata from `app.db.base`.
- Imports model modules so autogenerate sees tables.
- Generates migration into `alembic/versions`.

First migration:

- Create `users`.
- Create `customers`.
- Create `properties`.
- Create `projects`.
- Create `events`.

Acceptance:

- `alembic upgrade head` creates tables locally.
- `alembic downgrade -1` works during local testing.

### Step 6: Add Health Endpoint

Create:

```text
apps/api/app/routers/
  __init__.py
  health.py
```

Endpoint:

- `GET /health`

Response:

```json
{
  "status": "ok",
  "service": "floorplan-api"
}
```

Rules:

- Health endpoint should not require database by default.
- Add DB health later as a separate readiness endpoint if needed.

Acceptance:

- Test passes with FastAPI test client.

### Step 7: Add Test Setup

Create:

```text
apps/api/tests/conftest.py
apps/api/tests/test_health.py
```

Test requirements:

- Use FastAPI test client or `httpx`.
- Health endpoint test must run without external services.
- Add placeholder structure for future DB tests.

Acceptance:

- `pytest apps/api` passes.

### Step 8: Add Developer Commands

Document commands in the plan first, then later in repo docs when executing.

Target commands:

```bash
cd apps/api
uvicorn app.main:app --reload
pytest
alembic upgrade head
```

Optional scripts later:

```text
scripts/dev_api.sh
scripts/test_api.sh
scripts/migrate_api.sh
```

Acceptance:

- A developer can start API, run tests, and run migrations with clear commands.

### Step 9: Verify Streamlit Is Untouched

Before closing Phase 1:

- Confirm no Streamlit customer flow files were changed unless strictly necessary.
- Existing command remains conceptually valid:

```bash
PYTHONPATH=src:vendor/acala_engine/src streamlit run src/app.py
```

Acceptance:

- Phase 1 backend foundation does not break the MVP.

### Phase 1 Done Checklist

Phase 1 is complete only when:

- `apps/api` exists.
- FastAPI app boots.
- `/health` returns OK.
- SQLAlchemy DB module exists.
- Alembic is configured.
- First migration runs.
- API tests pass.
- Existing Streamlit MVP has not been refactored.
- No planner, frontend, payment, or email work leaked into Phase 1.

### Phase 1 Risk List

Main risks:

- Accidentally starting planner refactor too early.
- Overdesigning DB models before API flow exists.
- Mixing current Streamlit env behavior with new API config.
- Letting Alembic imports become fragile because model imports are scattered.

Mitigations:

- Keep Phase 1 tables foundational only.
- Keep planner untouched.
- Centralize SQLAlchemy metadata imports.
- Add tests immediately, even if small.

## Phase 2 Implementation Checklist

Purpose: create a backend-safe planner boundary while preserving the existing working Streamlit MVP.

Phase 2 should not move all code at once. It should first introduce a clean wrapper around the current planner workflow, then gradually extract reusable modules.

### Step 1: Define Planner Boundary Contracts

Create planner contract types before moving logic.

Target file:

```text
packages/planner/planner/contracts.py
```

Core request/response contracts:

- `PlannerWorkspace`
- `UploadInput`
- `ProcessingRequest`
- `ProcessingResult`
- `ReviewValidationRequest`
- `ReviewValidationResult`
- `ReviewApprovalRequest`
- `ReviewApprovalResult`
- `RiskBuildRequest`
- `RiskBuildResult`
- `ProposalBuildRequest`
- `ProposalBuildResult`
- `KitBuildRequest`
- `KitBuildResult`

Contract rules:

- Contracts should use plain Python dataclasses or Pydantic models.
- Do not reference Streamlit.
- Do not reference FastAPI.
- Use paths/URIs and JSON-like payloads.
- Keep contracts close to existing `src/domain/contracts.py`, but do not blindly copy UI-specific view models.

Acceptance:

- Planner contracts import without importing Streamlit.
- Existing app remains untouched.

### Step 2: Create Planner Package Skeleton

Create:

```text
packages/planner/
  pyproject.toml
  planner/
    __init__.py
    contracts.py
    errors.py
    workspaces.py
    artifacts.py
    processing.py
    review.py
    risk.py
    proposal.py
    kit.py
  tests/
    __init__.py
```

Rules:

- Start with wrapper modules that call existing `src/services/*`.
- Do not duplicate planner algorithms.
- Do not remove existing `src/services/*` yet.
- Keep imports explicit and boring.

Acceptance:

- Package can be imported in tests.
- No customer-facing behavior changes.

### Step 3: Workspace Wrapper

Target:

```text
packages/planner/planner/workspaces.py
```

Responsibilities:

- Create/get workspace for a project/run.
- Keep compatibility with current local workspace layout.
- Hide future storage differences behind a small API.

Initial behavior:

- Use local filesystem.
- Reuse the current `WorkspaceService` behavior if possible.
- Map API concepts to workspace IDs:
  - `project_id`
  - `planner_run_id`
  - local workspace root/prefix

Acceptance:

- Test can create a workspace without Streamlit.
- Workspace has input, processing, review, proposal, exports directories.

### Step 4: Artifact Wrapper

Target:

```text
packages/planner/planner/artifacts.py
```

Responsibilities:

- Read JSON.
- Write JSON.
- Write images.
- Copy artifacts.
- Return artifact metadata useful for API persistence.

Initial behavior:

- Reuse current `ArtifactStore` behavior.
- Keep local paths for Phase 2.

Acceptance:

- Artifact wrapper can read/write/copy local files.
- No object storage yet.

### Step 5: Processing Wrapper

Target:

```text
packages/planner/planner/processing.py
```

Responsibilities:

- Save upload.
- Run the existing floorplan processing pipeline.
- Report progress via callback.
- Return artifact paths and status.

Initial source to wrap:

- `src/services/floorplan_processing_service.py`
- `src/infrastructure/pipeline_runner.py`

Contract:

- Input: workspace + upload path.
- Output: status, review bundle path, preview paths, error message, step04 dir.

Acceptance:

- A Python test/script can process an existing upload without Streamlit.
- Result shape is stable enough for API.

### Step 6: Review Wrapper

Target:

```text
packages/planner/planner/review.py
```

Responsibilities:

- Build validation state.
- Apply corrections.
- Approve review.
- Return approved review artifact paths.

Initial source to wrap:

- `src/services/review_service.py`
- `src/review_bundle_io.py`

Acceptance:

- Test can validate review bundle.
- Test can approve review with markers/corrections.
- Blocking errors are returned as data, not Streamlit UI messages.

### Step 7: Risk Wrapper

Target:

```text
packages/planner/planner/risk.py
```

Responsibilities:

- Build risk view/artifacts from approved review.
- Return summary and overlay path.

Initial source to wrap:

- `src/services/risk_service.py`

Acceptance:

- Test can generate risk overlay from approved review artifacts.

### Step 8: Proposal Wrapper

Target:

```text
packages/planner/planner/proposal.py
```

Responsibilities:

- Generate proposal for one security level.
- Return devices, counts, summary, proposal/report/overlay paths.

Initial source to wrap:

- `src/services/proposal_service.py`
- `vendor/acala_engine`

Acceptance:

- Test can generate Basic/Recommended/Maximum proposals from approved review.
- Device counts match current behavior for a known fixture.

### Step 9: Kit Wrapper

Target:

```text
packages/planner/planner/kit.py
```

Responsibilities:

- Convert proposal output into kit items.
- Return device names, quantities, purposes.

Initial source to wrap:

- `src/services/kit_service.py`

Acceptance:

- Test can build kit summary from a proposal.

### Step 10: Add Planner Smoke Script

Create a script that runs the wrapped planner flow without Streamlit.

Target:

```text
scripts/run_planner_flow.py
```

Input:

- Existing image/PDF path or existing fixture/workspace path.

Output:

- Review bundle path.
- Approved review path if test markers are supplied.
- Risk overlay path.
- Proposal paths.
- Kit summary.

Rules:

- Script is for developer validation.
- It should not become product API.

Acceptance:

- Developer can prove planner flow outside Streamlit.

### Step 11: Add Planner Regression Tests

Target:

```text
tests/planner/
  test_workspace_wrapper.py
  test_artifacts_wrapper.py
  test_review_wrapper.py
  test_proposal_wrapper.py
```

Test scope:

- Start with small tests that do not require Roboflow network calls.
- Use existing review bundles or fixture artifacts if available.
- Add network-dependent processing test only as optional/integration.

Rules:

- Avoid making CI depend on Roboflow.
- Protect deterministic parts first: review, risk, proposal, kit.

Acceptance:

- Planner tests run without Streamlit.
- Tests do not require customer UI.

### Step 12: API Integration Point

After wrappers work, connect `apps/api` to planner package through a service.

Target:

```text
apps/api/app/services/planner_orchestrator.py
```

Responsibilities:

- Translate API project/run IDs into planner workspace.
- Call planner wrapper functions.
- Persist planner status/artifacts later in Phase 3.

Phase 2 acceptance:

- Orchestrator can be called from a test with fake/minimal DB dependencies.
- No full upload API integration required yet.

### Phase 2 Done Checklist

Phase 2 is complete only when:

- `packages/planner` exists.
- Planner contracts exist.
- Wrappers import without Streamlit.
- Workspace and artifact wrappers work locally.
- Review/proposal/kit wrappers can run from tests or scripts.
- API has a planner orchestrator entry point.
- Existing Streamlit app still works.
- No object storage, pricing, checkout, or frontend work leaked into Phase 2.

### Phase 2 Risk List

Main risks:

- Accidentally rewriting working planner logic.
- Moving too much code at once.
- Letting wrapper contracts become UI-specific.
- Introducing network dependency into all tests.
- Breaking Streamlit imports while extracting shared code.

Mitigations:

- Wrap first, move later.
- Add tests before deleting or relocating code.
- Keep Streamlit-specific code in `src/ui` and `src/application`.
- Keep Roboflow-dependent tests separate from deterministic planner tests.
- Preserve artifact contracts until the API is stable.

## Phase 3 Implementation Checklist

Purpose: expose the first real backend product workflow through API: create a project, save soft qualification, upload a floorplan, start a planner run, poll processing status, and persist generated artifacts.

Phase 3 is the first phase where the new backend starts behaving like the future product backend. It should still use local storage and the planner wrappers from Phase 2.

### Step 1: Add Phase 3 Database Tables

Add or complete models/migrations for:

```text
floorplan_uploads
planner_runs
artifacts
```

Required relationships:

- `floorplan_uploads.project_id -> projects.id`
- `planner_runs.project_id -> projects.id`
- `planner_runs.floorplan_upload_id -> floorplan_uploads.id`
- `artifacts.project_id -> projects.id`
- `artifacts.planner_run_id -> planner_runs.id` nullable

Required indexes:

- `floorplan_uploads.project_id`
- `planner_runs.project_id`
- `planner_runs.status`
- `artifacts.project_id`
- `artifacts.kind`

Acceptance:

- Migration creates tables.
- Models import cleanly.
- Existing Phase 1 tests still pass.

### Step 2: Implement Project Service

Target:

```text
apps/api/app/services/project_service.py
```

Responsibilities:

- Create self-serve project.
- Create sales-assisted project if authenticated user is supplied later.
- Save/update qualification data.
- Update project status and current step.
- Enforce simple state transitions.

Initial project statuses used in Phase 3:

- `started`
- `qualified`
- `uploaded`
- `processing`
- `failed`

Acceptance:

- Service tests can create project.
- Service tests can save qualification.
- Project can remain anonymous until checkout.

### Step 3: Implement Project Routes

Target:

```text
apps/api/app/routers/projects.py
```

Endpoints:

- `POST /api/projects`
- `GET /api/projects/{project_id}`
- `PATCH /api/projects/{project_id}/qualification`

Rules:

- Self-serve project creation does not require auth.
- Response should include current status and current step.
- Qualification endpoint updates property context without requiring customer identity.

Acceptance:

- API tests cover create, get, and qualification update.

### Step 4: Implement Local Storage Adapter

Target:

```text
apps/api/app/adapters/storage/
  __init__.py
  base.py
  local.py
```

Storage adapter interface:

- `save_bytes(key, data, content_type) -> StoredObject`
- `read_bytes(key) -> bytes`
- `exists(key) -> bool`
- `url_for(key) -> str`
- `delete(key)` optional for later

Local adapter behavior:

- Writes under `LOCAL_STORAGE_ROOT`.
- Uses project/run scoped keys.
- Returns local file path or development URL placeholder.

Key convention:

```text
projects/{project_id}/uploads/{upload_id}/{safe_filename}
projects/{project_id}/runs/{planner_run_id}/...
```

Acceptance:

- Storage tests save/read bytes.
- Adapter does not depend on FastAPI.

### Step 5: Implement Upload Service

Target:

```text
apps/api/app/services/upload_service.py
```

Responsibilities:

- Validate file extension and MIME type.
- Calculate SHA-256 checksum.
- Save upload through storage adapter.
- Create `floorplan_uploads` row.
- Update project status to `uploaded`.
- Generate preview if simple image preview is easy; otherwise store preview generation as a later task.

Allowed file extensions:

- `pdf`
- `png`
- `jpg`
- `jpeg`

Validation rules:

- Reject unsupported extension.
- Reject empty files.
- Store validation error in DB.
- Do not run planner on invalid upload.

Acceptance:

- Service tests cover valid image upload.
- Service tests cover unsupported file.
- Upload record stores checksum, MIME, size, storage URI.

### Step 6: Implement Upload Routes

Target:

```text
apps/api/app/routers/uploads.py
```

Endpoint:

- `POST /api/projects/{project_id}/floorplan-uploads`

Request:

- Multipart file.

Response:

- `floorplan_upload_id`
- `validation_status`
- `original_filename`
- `file_size_bytes`
- `preview_url` nullable

Rules:

- Return friendly validation errors.
- Do not expose raw local filesystem paths to the frontend if avoidable.

Acceptance:

- API test uploads a small test file.
- API test rejects unsupported file.

### Step 7: Implement Planner Run Service

Target:

```text
apps/api/app/services/planner_run_service.py
```

Responsibilities:

- Create planner run row.
- Start planner processing using Phase 2 planner orchestrator.
- Persist status transitions.
- Persist high-level phase/progress.
- Persist error information.
- Register generated artifacts.

Initial execution mode:

- Synchronous execution is acceptable for local Phase 3 if simpler.
- Design API status model so it can become background/async later.

Recommended status transitions:

```text
queued -> running -> succeeded
queued -> running -> failed
queued -> cancelled
```

Planner phase names:

- `queued`
- `saving_upload`
- `reading_floorplan`
- `detecting_structure`
- `building_review_bundle`
- `completed`
- `failed`

Acceptance:

- Service can create planner run.
- Service can update run status.
- Service can record failure without crashing API process.

### Step 8: Implement Planner Run Routes

Target:

```text
apps/api/app/routers/planner_runs.py
```

Endpoints:

- `POST /api/projects/{project_id}/planner-runs`
- `GET /api/planner-runs/{planner_run_id}`

`POST` request:

- `floorplan_upload_id`

`GET` response:

- `planner_run_id`
- `project_id`
- `status`
- `phase`
- `progress`
- `error_code`
- `error_message`
- `started_at`
- `finished_at`
- `artifacts`

Rules:

- `POST` requires valid upload.
- If synchronous in Phase 3, `POST` may block locally, but response/status contract should still look like a job.
- Later background worker can reuse the same DB status model.

Acceptance:

- API tests can create planner run row.
- API tests can poll status.
- Failure status returns sanitized error.

### Step 9: Artifact Persistence

Target:

```text
apps/api/app/services/artifact_service.py
```

Responsibilities:

- Create artifact records for uploads and generated outputs.
- Normalize artifact `kind`.
- Store URI, MIME, checksum if available.
- Link artifact to project and planner run.

Phase 3 artifact kinds:

- `upload`
- `upload_preview`
- `roboflow_json`
- `review_bundle`
- `review_preview`

Rules:

- Do not store blobs in DB.
- Artifacts should be queryable by project.
- Future phases add review/risk/proposal artifacts.

Acceptance:

- Planner run success creates artifact rows for generated review bundle and preview.
- Project response can include relevant artifact references.

### Step 10: Event Tracking For Phase 3

Target:

```text
apps/api/app/services/event_service.py
apps/api/app/routers/events.py
```

Endpoint:

- `POST /api/events`

Initial event names:

- `project_started`
- `qualification_completed`
- `floorplan_upload_started`
- `floorplan_upload_validated`
- `floorplan_upload_failed`
- `floorplan_upload_submitted`
- `processing_started`
- `processing_succeeded`
- `processing_failed`

Rules:

- Event ingestion should not block main user flow.
- Store project ID when available.
- Store anonymous session ID when project is not available.

Acceptance:

- API test records event.
- Invalid analytics payload does not crash product endpoints.

### Step 11: API Response Shape For Frontend Polling

Project GET should be enough for frontend resume basics.

`GET /api/projects/{project_id}` should include:

- `project_id`
- `status`
- `current_step`
- `qualification`
- `active_upload`
- `latest_planner_run`
- `available_artifacts`

Planner run GET should be enough for progress screen.

Rules:

- Frontend should not need to inspect DB-shaped raw rows.
- Response should be product-oriented.

Acceptance:

- API tests assert response shape.

### Step 12: Phase 3 Integration Test

Target:

```text
apps/api/tests/test_project_upload_flow.py
```

Test path:

1. Create project.
2. Save qualification.
3. Upload test floorplan file.
4. Create planner run.
5. Poll planner run.
6. Verify project status changed.
7. Verify artifact records exist if run succeeds.

If full planner processing is too heavy for normal tests:

- Use fake planner orchestrator in API tests.
- Keep real planner integration as optional/manual test.

Acceptance:

- Test proves API workflow without requiring Streamlit.

### Phase 3 Done Checklist

Phase 3 is complete only when:

- Project APIs exist.
- Qualification can be saved.
- Upload API exists and validates files.
- Local storage adapter works.
- Planner run rows can be created and polled.
- Planner run status/errors are persisted.
- Artifact records are created.
- Phase 3 events can be recorded.
- API tests cover project/upload/run flow.
- Existing Streamlit MVP still works.
- No review UI, pricing, checkout, frontend, payment, or email work leaked into Phase 3.

### Phase 3 Risk List

Main risks:

- Running long planner processing synchronously and blocking API requests.
- Accidentally exposing local filesystem paths to frontend.
- Creating artifact records that cannot later map to object storage.
- Making API tests depend on Roboflow.
- Letting project status and planner run status become inconsistent.

Mitigations:

- Keep job status contract even if execution is synchronous at first.
- Use storage adapter URIs instead of raw paths in API responses.
- Use fake planner orchestrator for normal API tests.
- Keep real Roboflow processing as manual/integration test.
- Centralize status transitions in services.

## Phase 4 Implementation Checklist

Purpose: expose the current MVP value creation path through the API: load review state, autosave corrections, approve the floorplan, generate risk diagnosis, generate package proposals, list proposals, and select the package the customer wants to price.

Phase 4 should still avoid pricing, checkout, payment, email, and frontend work. It is about turning processed floorplan artifacts into approved recommendations through backend APIs.

### Step 1: Add Phase 4 Database Tables

Add or complete models/migrations for:

```text
reviews
proposals
```

Required relationships:

- `reviews.project_id -> projects.id`
- `reviews.planner_run_id -> planner_runs.id`
- `proposals.project_id -> projects.id`
- `proposals.planner_run_id -> planner_runs.id`
- `proposals.review_id -> reviews.id`
- `proposals.overlay_artifact_id -> artifacts.id` nullable
- `proposals.proposal_artifact_id -> artifacts.id` nullable
- `proposals.report_artifact_id -> artifacts.id` nullable
- `projects.selected_proposal_id -> proposals.id` nullable

Required indexes:

- `reviews.project_id`
- `reviews.status`
- `proposals.project_id`
- `proposals.security_level`
- `proposals.status`

Acceptance:

- Migration creates review/proposal tables.
- Existing Phase 1-3 tests still pass.

### Step 2: Review Service

Target:

```text
apps/api/app/services/review_service.py
```

Responsibilities:

- Load generated review bundle from artifacts.
- Load or create review draft.
- Validate draft corrections and markers through planner wrapper.
- Autosave review draft.
- Approve review.
- Persist approved marker/correction snapshot.
- Create approved review artifact records.
- Update project status.

Review statuses:

- `draft`
- `approved`
- `rejected`

Rules:

- There can be multiple review records over time, but one active approved review should drive proposals.
- Approval requires a successful planner run and review bundle artifact.
- Blocking validation errors prevent approval.
- API returns validation data, not Streamlit messages.

Acceptance:

- Service can load review state for a processed project.
- Service can autosave draft markers/corrections.
- Service can approve valid review.
- Service rejects invalid approval with structured errors.

### Step 3: Review Routes

Target:

```text
apps/api/app/routers/reviews.py
```

Endpoints:

- `GET /api/projects/{project_id}/review`
- `PATCH /api/projects/{project_id}/review`
- `POST /api/projects/{project_id}/review/approve`

`GET` response:

- `review_id` nullable.
- Review status.
- Preview/artifact URLs.
- Current markers.
- Current corrections.
- Validation summary.
- Whether approval is allowed.

`PATCH` request:

- `main_entry_json`
- `electric_board_json`
- `struct_patch_json`

`POST approve` response:

- `review_id`
- `status`
- `approved_at`
- Approved artifact references.
- Validation summary.

Acceptance:

- API tests cover load, autosave, approve success, approve blocked.

### Step 4: Review Artifact Rules

Phase 4 artifact kinds:

- `review_approved`
- `corrected_preview`

Rules:

- Approved review artifacts are immutable.
- Draft corrections can be updated, but approved snapshots should not be silently overwritten.
- If user changes review after approval, create new draft/review version or mark old proposals stale later.

Acceptance:

- Approval creates artifact rows.
- Project can query approved review artifact.

### Step 5: Risk Service

Target:

```text
apps/api/app/services/risk_service.py
```

Responsibilities:

- Require approved review.
- Call planner risk wrapper.
- Persist risk summary and overlay artifact.
- Update project status to `diagnosed`.

Phase 4 artifact kinds:

- `risk_overlay`

Rules:

- Risk generation should be idempotent for the same approved review where possible.
- If risk overlay already exists for current review, return existing unless regeneration is requested.
- Customer API should return simple risk story data, not raw planner internals.

Acceptance:

- Service generates or fetches risk diagnosis.
- Risk artifact row exists.

### Step 6: Risk Route

Target:

```text
apps/api/app/routers/risk.py
```

Endpoint:

- `POST /api/projects/{project_id}/risk`

Response:

- `summary_text`
- `risk_overlay_url`
- `artifact_id`
- `status`

Acceptance:

- API test generates risk using fake planner wrapper.
- Missing approved review returns clear error.

### Step 7: Proposal Service

Target:

```text
apps/api/app/services/proposal_service.py
```

Responsibilities:

- Require approved review.
- Generate proposal for one or more security levels.
- Persist proposal rows.
- Persist proposal artifacts.
- Return package comparison data.
- Mark project `proposal_ready` when at least one ready proposal exists.

Security level mapping:

- `basic -> min`
- `recommended -> optimal`
- `maximum -> max`

Proposal statuses:

- `generating`
- `ready`
- `failed`
- `archived`

Phase 4 artifact kinds:

- `proposal_json`
- `proposal_report`
- `proposal_overlay`

Rules:

- Generate levels independently.
- Recommended should be default selected only after ready.
- Proposal rows must store device counts and devices JSON.
- Raw planner warnings/errors should not be part of the default customer response.
- Technical report remains available to admin/debug only.

Acceptance:

- Service generates proposal for each level.
- Service can list ready proposals.
- Service records failures without crashing the project.

### Step 8: Proposal Routes

Target:

```text
apps/api/app/routers/proposals.py
```

Endpoints:

- `POST /api/projects/{project_id}/proposals`
- `GET /api/projects/{project_id}/proposals`
- `POST /api/projects/{project_id}/proposal-selection`

`POST proposals` request:

- Optional `security_levels`.
- Default: `basic`, `recommended`, `maximum`.

`GET proposals` response:

- List of proposal cards:
  - `proposal_id`
  - `security_level`
  - `label`
  - `status`
  - `summary_text`
  - `device_counts`
  - `total_devices`
  - `overlay_url`
  - `is_recommended`
  - `is_selected`

`POST proposal-selection` request:

- `proposal_id`

Rules:

- Cannot select failed proposal.
- Cannot select proposal from another project.
- Selecting proposal updates `projects.selected_proposal_id` and `selected_security_level`.

Acceptance:

- API tests cover generate/list/select.
- Selecting proposal is required before Phase 5 pricing.

### Step 9: Proposal Comparison Response Shape

The frontend should not need to understand planner internals.

Customer-facing proposal card should include:

- Package name.
- Package positioning copy.
- Total device count.
- Device count summary.
- Overlay URL.
- Simple explanation of what changed.
- Recommended badge.

Admin/debug detail can include:

- Proposal artifact URI.
- Report artifact URI.
- Planner warnings.
- Planner errors.

Rules:

- Keep customer response clean.
- Add admin endpoints later if deeper technical inspection is needed.

Acceptance:

- API snapshot/contract test verifies customer proposal response shape.

### Step 10: Phase 4 Events

Add event names:

- `review_entered`
- `review_draft_saved`
- `review_approval_blocked`
- `review_approved`
- `risk_generated`
- `risk_viewed`
- `proposal_generation_started`
- `proposal_generated`
- `proposal_generation_failed`
- `proposal_level_selected`

Rules:

- Events are analytics only.
- Business state remains in review/proposal/project tables.

Acceptance:

- Key service actions can emit events through `EventService` or allow frontend to record them.

### Step 11: Phase 4 Integration Test

Target:

```text
apps/api/tests/test_review_risk_proposal_flow.py
```

Test path:

1. Create processed project using fake planner artifacts.
2. Load review.
3. Save review draft.
4. Approve review.
5. Generate risk.
6. Generate proposals.
7. List proposals.
8. Select recommended proposal.

If real planner artifacts are available:

- Add optional integration test using known review bundle.

Acceptance:

- Flow works without Streamlit.
- Fake planner wrappers can be used for normal API tests.

### Phase 4 Done Checklist

Phase 4 is complete only when:

- Review DB model and migration exist.
- Proposal DB model and migration exist.
- Review load/autosave/approve APIs exist.
- Risk generation API exists.
- Proposal generation/list/select APIs exist.
- Review/risk/proposal artifacts are persisted.
- Project status reaches `proposal_ready`.
- Selected proposal is stored on project.
- API tests cover review-to-proposal flow.
- Existing Streamlit MVP still works.
- No pricing, checkout, payment, email, or frontend work leaked into Phase 4.

### Phase 4 Risk List

Main risks:

- Review API becomes too close to current matrix-editor UI.
- Customer response exposes too many technical planner details.
- Proposal generation for multiple levels becomes slow/blocking.
- User edits review after proposals exist, making proposals stale.
- Proposal artifacts are overwritten instead of versioned.

Mitigations:

- Keep API product-oriented and hide technical details by default.
- Generate proposal levels independently and allow later async execution.
- Tie proposals to `review_id`.
- If review changes after approval, mark old proposals archived/stale in a later refinement.
- Treat generated proposal artifacts as immutable per proposal row.

## Phase 5 Implementation Checklist

Purpose: convert a selected technical proposal into a sellable, itemized final kit price. This phase creates the product catalog, device-to-product mapping, price catalog, immutable price snapshots, kit line items, and pricing API.

Phase 5 is still not checkout. It answers: “What exactly is the customer buying, and what is the final hardware kit price?”

### Step 1: Add Phase 5 Database Tables

Add or complete models/migrations for:

```text
products
price_catalog_items
kit_price_snapshots
kit_line_items
```

Required relationships:

- `price_catalog_items.product_id -> products.id`
- `kit_price_snapshots.project_id -> projects.id`
- `kit_price_snapshots.proposal_id -> proposals.id`
- `kit_line_items.kit_price_snapshot_id -> kit_price_snapshots.id`
- `kit_line_items.product_id -> products.id`

Required indexes:

- `products.sku` unique.
- `products.device_type`.
- `products.active`.
- `price_catalog_items.product_id`.
- `price_catalog_items.active`.
- `price_catalog_items.effective_from`.
- `kit_price_snapshots.project_id`.
- `kit_price_snapshots.proposal_id`.
- `kit_price_snapshots.status`.
- `kit_line_items.kit_price_snapshot_id`.

Acceptance:

- Migration creates catalog/pricing tables.
- Existing Phase 1-4 tests still pass.

### Step 2: Define Product Catalog Model

Target:

```text
apps/api/app/db/models/catalog.py
```

Product fields:

- `id`
- `sku`
- `device_type`
- `name`
- `description`
- `category`
- `active`
- `created_at`
- `updated_at`

Initial planner device types:

- `panel`
- `keyboard`
- `magnetic`
- `pir`
- `pircam`
- `siren_indoor`
- `siren_outdoor`

Rules:

- `device_type` must map planner output to sellable product.
- Product can be inactive, but inactive products cannot be priced for checkout.
- A device type can map to one default active product in v1.
- More advanced variants can come later.

Acceptance:

- Product model supports every current planner device type.

### Step 3: Define Price Catalog Model

Target:

```text
apps/api/app/db/models/catalog.py
```

Price fields:

- `id`
- `product_id`
- `currency`
- `unit_price_cents`
- `effective_from`
- `effective_to`
- `active`
- `created_at`
- `updated_at`

Rules:

- Store money as integer cents.
- Do not store floats.
- Active price must be found by product, currency, and effective date.
- If multiple active prices match, fail loudly in service/tests.
- Catalog price changes must not mutate old price snapshots.

Acceptance:

- Price lookup can find active price for a product.
- Missing price creates clear pricing error.

### Step 4: Seed Initial Catalog Data

Create a seed mechanism, not hardcoded prices inside pricing logic.

Target options:

- `apps/api/app/db/seeds/catalog.py`
- or `scripts/seed_catalog.py`

Initial seed should create:

- One product per planner device type.
- One active price per product for the default currency.

Default currency:

- Use a config value such as `DEFAULT_CURRENCY`.

Rules:

- Seed values can be placeholders during development.
- The plan must make obvious that real prices need business approval before launch.
- Do not put real production prices in code without review.

Acceptance:

- Local/dev DB can be seeded.
- Pricing tests can rely on deterministic seed data.

### Step 5: Pricing Service

Target:

```text
apps/api/app/services/pricing_service.py
```

Responsibilities:

- Load selected proposal.
- Read proposal device counts.
- Map each planner `device_type` to active product.
- Resolve active price for each product.
- Calculate line items.
- Calculate subtotal, tax, discount, total.
- Create immutable `kit_price_snapshots`.
- Create `kit_line_items`.
- Expire or cancel old draft snapshots if needed.

Input:

- `project_id`
- `proposal_id`
- `currency`

Output:

- `kit_price_snapshot_id`
- line items
- subtotal
- tax
- discount
- total
- status
- expiration timestamp

Rules:

- Backend is the only source of price calculation.
- Frontend must never calculate totals.
- A proposal must be `ready`.
- Proposal must belong to project.
- If selected proposal changes, create a new price snapshot.
- If catalog mapping is missing, block checkout and create a clear error.
- Hardware kit only in v1 unless explicitly changed.

Acceptance:

- Pricing service creates snapshot and line items from proposal device counts.
- Exact cents are tested.

### Step 6: Tax, Discount, And Total Rules

V1 default:

- `subtotal_cents`: sum of line item subtotals.
- `tax_cents`: `0` unless tax calculation is explicitly added.
- `discount_cents`: `0` unless discount feature is explicitly added.
- `total_cents`: `subtotal_cents + tax_cents - discount_cents`.

Rules:

- Keep fields even if zero, so checkout model does not change later.
- Do not introduce coupons/discounts in Phase 5.
- Do not introduce installation/service fees in Phase 5.

Acceptance:

- Tests prove total formula.
- API response clearly distinguishes subtotal/tax/discount/total.

### Step 7: Price Snapshot Expiration

Purpose:

- Prevent stale catalog prices from living forever before checkout.

Default:

- Price snapshot expires after a configurable duration, such as 24 hours.

Statuses:

- `draft`
- `checkout_started`
- `paid`
- `expired`
- `cancelled`

Rules:

- Draft snapshots can expire.
- Paid snapshots never change.
- Checkout must use a non-expired snapshot.
- If snapshot expired, user creates/reviews a new one.

Acceptance:

- Pricing service sets `expires_at`.
- Expired snapshot cannot start checkout in Phase 6.

### Step 8: Pricing Routes

Target:

```text
apps/api/app/routers/pricing.py
```

Endpoints:

- `POST /api/projects/{project_id}/kit-price-snapshots`
- `GET /api/kit-price-snapshots/{snapshot_id}`

`POST` request:

- `proposal_id`
- optional `currency`

`POST` response:

- `kit_price_snapshot_id`
- `status`
- `currency`
- `line_items`
- `subtotal_cents`
- `tax_cents`
- `discount_cents`
- `total_cents`
- `expires_at`

`GET` response:

- Snapshot fields.
- Proposal/package summary.
- Line items.
- Whether snapshot can be used for checkout.

Rules:

- Cannot price failed proposal.
- Cannot price proposal from another project.
- Cannot price proposal with missing product/price mappings.

Acceptance:

- API tests cover create/get snapshot.
- API tests cover missing product mapping.

### Step 9: Customer-Facing Price Response Shape

Line item response:

- `sku`
- `name`
- `device_type`
- `purpose`
- `quantity`
- `unit_price_cents`
- `subtotal_cents`

Snapshot response:

- `selected_security_level`
- `package_label`
- `line_items`
- `subtotal_cents`
- `tax_cents`
- `discount_cents`
- `total_cents`
- `currency`
- `expires_at`
- `checkout_available`
- `blocking_reason` nullable

Rules:

- Include display copy enough for final kit screen.
- Do not include raw planner coordinate/device placement details in price response.
- Proposal detail page can separately show overlay and device placement visuals.

Acceptance:

- Response can power the final kit price screen without extra DB-shaped calls.

### Step 10: Phase 5 Events

Add event names:

- `kit_price_requested`
- `kit_price_created`
- `kit_price_failed`
- `kit_price_viewed`
- `kit_price_expired`

Rules:

- Pricing failures are important sales/product signals.
- Missing catalog mapping should emit an event or be visible in logs/admin later.

Acceptance:

- Pricing service can record success/failure event hooks.

### Step 11: Phase 5 Integration Test

Target:

```text
apps/api/tests/test_pricing_flow.py
```

Test path:

1. Seed products and prices.
2. Create project with ready proposal.
3. Select proposal.
4. Create price snapshot.
5. Verify line items.
6. Verify exact subtotal/total cents.
7. Fetch snapshot.
8. Verify checkout availability.

Failure tests:

- Missing product mapping blocks pricing.
- Missing active price blocks pricing.
- Failed proposal cannot be priced.
- Proposal from another project cannot be priced.

Acceptance:

- Pricing is deterministic and fully backend-owned.

### Phase 5 Done Checklist

Phase 5 is complete only when:

- Products table exists.
- Price catalog table exists.
- Kit price snapshots table exists.
- Kit line items table exists.
- Seed catalog mechanism exists.
- Pricing service creates immutable snapshots.
- Pricing API can create/fetch final kit price.
- Money uses integer cents.
- Missing catalog mapping blocks checkout clearly.
- API tests cover successful and failed pricing.
- No checkout, payment, email, frontend, or installation pricing work leaked into Phase 5.

### Phase 5 Risk List

Main risks:

- Treating generated planner device type as directly sellable without product mapping.
- Letting frontend calculate price.
- Price catalog changes mutating old orders/snapshots.
- Mixing installation/service pricing into hardware kit price before rules are clear.
- Using placeholder prices accidentally in production.

Mitigations:

- Require product mapping for every planner device type.
- Create immutable price snapshots.
- Store line item name/SKU/unit price snapshots.
- Keep installation pricing out of v1.
- Mark seed prices as dev/demo until business-approved prices are loaded.

## Phase 6 Implementation Checklist

Purpose: convert a valid price snapshot into a paid order through provider-agnostic checkout, verified payment webhooks, idempotent order creation, customer confirmation email, and sales visibility.

Phase 6 is the first money phase. It must be conservative: backend owns order creation, provider webhooks are verified, repeated webhook events are idempotent, and email failures never erase paid orders.

### Step 1: Add Phase 6 Database Tables And Fields

Add or complete models/migrations for:

```text
checkout_sessions
orders
emails
```

Also confirm Phase 5 fields support checkout:

- `kit_price_snapshots.status`
- `kit_price_snapshots.expires_at`
- `kit_price_snapshots.total_cents`
- `kit_price_snapshots.currency`

Required relationships:

- `checkout_sessions.project_id -> projects.id`
- `checkout_sessions.customer_id -> customers.id`
- `checkout_sessions.property_id -> properties.id`
- `checkout_sessions.kit_price_snapshot_id -> kit_price_snapshots.id`
- `orders.project_id -> projects.id`
- `orders.customer_id -> customers.id`
- `orders.property_id -> properties.id`
- `orders.proposal_id -> proposals.id`
- `orders.kit_price_snapshot_id -> kit_price_snapshots.id`
- `orders.checkout_session_id -> checkout_sessions.id`
- `emails.project_id -> projects.id` nullable
- `emails.order_id -> orders.id` nullable
- `emails.customer_id -> customers.id` nullable

Required indexes:

- `checkout_sessions.project_id`
- `checkout_sessions.provider`
- `checkout_sessions.provider_session_id`
- `checkout_sessions.status`
- `orders.order_number` unique
- `orders.project_id`
- `orders.customer_id`
- `orders.payment_status`
- `orders.fulfillment_status`
- `emails.order_id`
- `emails.kind`
- `emails.status`

Acceptance:

- Migration creates checkout/order/email tables.
- Existing Phase 1-5 tests still pass.

### Step 2: Define Payment Adapter Interface

Target:

```text
apps/api/app/adapters/payments/
  __init__.py
  base.py
  manual.py
```

Payment adapter protocol:

- `create_checkout_session(context) -> PaymentCheckoutSession`
- `verify_webhook(headers, raw_body) -> VerifiedPaymentEvent`
- `provider_name -> str`

`PaymentCheckoutSession` fields:

- `provider`
- `provider_session_id`
- `checkout_url`
- `amount_cents`
- `currency`
- `expires_at`
- `metadata`

`VerifiedPaymentEvent` fields:

- `provider`
- `provider_event_id`
- `provider_session_id`
- `payment_reference`
- `status`: `paid`, `failed`, `expired`, `cancelled`, `refunded`, `unknown`
- `amount_cents`
- `currency`
- `occurred_at`
- `raw_payload_safe`

Initial adapter:

- `ManualPaymentAdapter` or `TestPaymentAdapter`.

Rules:

- No real provider SDK in Phase 6 unless explicitly chosen later.
- Backend services use adapter interface only.
- Webhook verification exists even in manual/test adapter, so the architecture matches production.
- Raw provider payload storage must avoid sensitive payment details.

Acceptance:

- Unit tests can create fake checkout session.
- Unit tests can verify fake webhook event.

### Step 3: Define Email Adapter Interface

Target:

```text
apps/api/app/adapters/email/
  __init__.py
  base.py
  logging.py
```

Email adapter protocol:

- `send_email(message) -> EmailSendResult`
- `provider_name -> str`

`EmailMessage` fields:

- `to`
- `subject`
- `template_key`
- `template_data`
- `reply_to`
- `attachments` optional/deferred

`EmailSendResult` fields:

- `provider`
- `provider_message_id`
- `status`: `queued`, `sent`, `failed`
- `error_message`

Initial adapter:

- `LoggingEmailAdapter`, writing/logging the email intent but returning a stable result for tests.

Rules:

- Product services create typed email intents.
- Adapter owns provider-specific send behavior.
- Email failure does not rollback checkout/order.

Acceptance:

- Unit tests can send order confirmation through logging adapter.
- Failed adapter result updates `emails.status = failed`.

### Step 4: Checkout Service

Target:

```text
apps/api/app/services/checkout_service.py
```

Responsibilities:

- Validate project/proposal/snapshot readiness.
- Validate customer checkout data.
- Create or update customer.
- Create or update property service address.
- Create checkout session row.
- Call payment adapter to create provider checkout session.
- Store provider session ID and checkout URL.
- Mark `kit_price_snapshots.status = checkout_started`.
- Mark `projects.status = checkout_started`.

Required checkout input:

- `project_id`
- `kit_price_snapshot_id`
- `full_name`
- `email`
- `phone`
- `service_address`

Validation rules:

- Price snapshot must exist.
- Snapshot must belong to project.
- Snapshot must not be expired.
- Snapshot status must be `draft` or otherwise checkout-eligible.
- Snapshot total must be greater than zero.
- Project must have selected proposal matching snapshot proposal.
- Customer email is required.
- Full service address is required.

Acceptance:

- Checkout session can be created from valid price snapshot.
- Invalid/expired snapshot is rejected.
- Customer/property are persisted.

### Step 5: Checkout Routes

Target:

```text
apps/api/app/routers/checkout.py
```

Endpoint:

- `POST /api/checkout-sessions`

Request:

- `project_id`
- `kit_price_snapshot_id`
- customer fields
- service address fields

Response:

- `checkout_session_id`
- `provider`
- `checkout_url`
- `status`
- `amount_cents`
- `currency`
- `expires_at`

Rules:

- Do not accept amount from frontend.
- Do not accept line items from frontend.
- Frontend sends identity/address only; backend derives price from snapshot.

Acceptance:

- API tests cover valid checkout creation.
- API tests prove frontend-provided amount cannot alter price.

### Step 6: Payment Webhook Route

Target:

```text
apps/api/app/routers/webhooks.py
```

Endpoint:

- `POST /api/webhooks/payments/{provider}`

Responsibilities:

- Read raw body.
- Pass headers/raw body to payment adapter verification.
- Reject invalid signature/event.
- Pass verified event to order service.
- Return provider-appropriate success response.

Rules:

- Webhook route should not contain order business logic.
- Verification must happen before DB mutations.
- Unknown provider returns clear error.

Acceptance:

- Invalid webhook is rejected.
- Valid fake webhook updates checkout/order flow.

### Step 7: Order Service

Target:

```text
apps/api/app/services/order_service.py
```

Responsibilities:

- Process verified payment events.
- Update checkout session status.
- Validate amount/currency against price snapshot.
- Create paid order exactly once.
- Mark project paid.
- Mark price snapshot paid.
- Create order confirmation email intent.
- Create sales/admin notification visibility.

Order creation requirements:

- Verified event status is `paid`.
- Checkout session exists.
- Checkout session not already paid with order.
- Amount matches snapshot total.
- Currency matches snapshot currency.
- Snapshot is checkout-started or eligible from the session.
- Project/proposal/customer/property linkage is valid.

Idempotency rules:

- Store or check `provider_event_id` if available.
- Check existing order by `checkout_session_id`.
- Repeated paid webhook returns existing order result, not duplicate order.
- Order number generated server-side.

Failure rules:

- Valid failed payment event marks checkout session `failed`.
- Valid cancelled event marks checkout session `cancelled`.
- Valid expired event marks checkout session `expired`.
- Amount/currency mismatch must not create an order.
- If mismatch occurs, mark session failed or requires-review if that status is added later.

Acceptance:

- Paid webhook creates one order.
- Repeated paid webhook creates no duplicate.
- Amount mismatch creates no order.
- Failed payment creates no order.

### Step 8: Email Service

Target:

```text
apps/api/app/services/email_service.py
```

Responsibilities:

- Create `emails` row.
- Build template payload.
- Call email adapter.
- Persist send result.
- Support resend for admin/sales.

Email kinds in Phase 6:

- `order_confirmation`
- `sales_notification` optional if admin dashboard is not enough

Order confirmation template data:

- `order_number`
- `customer_full_name`
- `selected_security_level`
- `property_address`
- `currency`
- `total_paid`
- `line_items`
- `proposal_summary`
- `next_steps`
- `support_contact`

Rules:

- Confirmation email created after paid order.
- Email send failure does not rollback paid order.
- Failed email visible through order/admin read model.
- Resend creates a new email attempt row or clearly versioned attempt.

Acceptance:

- Order creation triggers confirmation email attempt.
- Email failure is persisted.
- Resend path can create another attempt.

### Step 9: Order Routes

Target:

```text
apps/api/app/routers/orders.py
```

Endpoints:

- `GET /api/orders/{order_id}`
- `GET /api/projects/{project_id}/order` optional convenience endpoint

Customer confirmation response:

- `order_id`
- `order_number`
- `payment_status`
- `fulfillment_status`
- `customer_summary`
- `property_address`
- `selected_package`
- `line_items`
- `total_cents`
- `currency`
- `paid_at`
- `confirmation_email_status`

Rules:

- Public/customer access must be protected later by token/session rules.
- In early local implementation, keep route simple but do not design around open order IDs forever.

Acceptance:

- Confirmation screen can be powered from order response.

### Step 10: Email Routes

Target:

```text
apps/api/app/routers/emails.py
```

Endpoints:

- `GET /api/orders/{order_id}/emails`
- `POST /api/orders/{order_id}/emails/order-confirmation`

Rules:

- Admin/sales only once auth exists.
- In Phase 6 tests, service-level permission can be deferred, but route should be marked admin-only in design.

Acceptance:

- Email attempts can be listed.
- Confirmation email can be resent.

### Step 11: Checkout Return/Pending Status

Frontend provider return is not proof of payment, but API should support pending checks.

Endpoint options:

- `GET /api/checkout-sessions/{checkout_session_id}`
- or include checkout status in project/order read models.

Response:

- `checkout_session_id`
- `status`
- `amount_cents`
- `currency`
- `order_id` nullable
- `can_retry`
- `failure_reason` nullable

Rules:

- Success page polls backend until order exists.
- Cancel page can show retry if snapshot still valid.
- Pending state should be user-friendly.

Acceptance:

- Tests cover checkout status before and after webhook.

### Step 12: Phase 6 Events

Add event names:

- `checkout_started`
- `checkout_session_created`
- `checkout_redirected`
- `payment_webhook_received`
- `payment_succeeded`
- `payment_failed`
- `payment_cancelled`
- `payment_amount_mismatch`
- `order_created`
- `confirmation_email_queued`
- `confirmation_email_sent`
- `confirmation_email_failed`

Rules:

- Payment events must not include sensitive card/payment data.
- Events are secondary to checkout/order tables.

Acceptance:

- Service hooks can record key checkout/order/email events.

### Step 13: Phase 6 Integration Tests

Target:

```text
apps/api/tests/test_checkout_order_email_flow.py
apps/api/tests/test_payment_webhook_idempotency.py
```

Happy path test:

1. Create project with selected ready proposal.
2. Create price snapshot.
3. Submit checkout details.
4. Verify checkout session.
5. Send fake paid webhook.
6. Verify order created.
7. Verify price snapshot paid.
8. Verify project paid.
9. Verify confirmation email attempted.
10. Fetch order details.

Failure tests:

- Expired snapshot blocks checkout.
- Amount mismatch blocks order.
- Duplicate paid webhook creates one order.
- Failed payment creates no order.
- Email adapter failure keeps order paid and stores failed email.

Acceptance:

- All Phase 6 tests pass without real payment/email providers.

### Phase 6 Done Checklist

Phase 6 is complete only when:

- Checkout session table exists.
- Orders table exists.
- Emails table exists.
- Payment adapter interface exists.
- Test/manual payment adapter exists.
- Email adapter interface exists.
- Logging email adapter exists.
- Checkout session API exists.
- Payment webhook API exists.
- Idempotent order creation works.
- Confirmation email is attempted after paid order.
- Email failure is persisted and visible.
- Order read API can power confirmation screen.
- Tests cover happy path and critical failures.
- No real provider, frontend, object storage, or full admin UI work leaked into Phase 6.

### Phase 6 Risk List

Main risks:

- Creating orders from frontend success redirects.
- Duplicate orders from repeated webhooks.
- Amount/currency mismatch creating paid orders.
- Email failure hiding a paid order from the business.
- Leaking sensitive payment data into logs/events.
- Letting checkout use stale price snapshots.

Mitigations:

- Only verified webhooks create orders.
- Enforce idempotency by checkout session and provider event ID.
- Validate amount and currency before order creation.
- Store confirmation email status and surface failures.
- Keep provider raw payload storage minimal/safe.
- Require non-expired immutable price snapshots.

## Phase 7 Implementation Checklist

Purpose: build the new customer-facing Next.js product on top of the Phase 1-6 API. This phase turns the backend workflow into a polished self-serve journey: landing, qualification, upload, analysis progress, guided review, risk story, proposal selection, final kit price, checkout, and confirmation.

Phase 7 should not add new backend business rules. It should consume the existing API and expose the product experience clearly.

### Step 1: Create Next.js App Skeleton

Create:

```text
apps/web/
  package.json
  next.config.ts
  tsconfig.json
  app/
    layout.tsx
    page.tsx
  components/
  lib/
  types/
```

Initial dependencies:

- Next.js.
- React.
- TypeScript.
- Tailwind CSS or chosen styling system.
- UI primitives library if selected, such as shadcn/ui/Radix.
- Optional animation library later, not required for first working flow.

Acceptance:

- Web app starts locally.
- Landing page renders.
- No API calls required for initial boot.

### Step 2: Frontend Config And API Client

Create:

```text
apps/web/lib/api-client.ts
apps/web/lib/routes.ts
apps/web/lib/events.ts
apps/web/types/api.ts
```

Responsibilities:

- Centralize API base URL.
- Wrap fetch requests.
- Normalize API errors.
- Define typed response shapes matching backend schemas.
- Provide event tracking helper.

Rules:

- UI components should not hardcode endpoint URLs.
- Money display should use backend cents values.
- Frontend must not calculate price totals.

Acceptance:

- API client can call `/health` or a simple backend endpoint.
- API error shape is usable by screens.

### Step 3: Design System Foundation

Create:

```text
apps/web/components/ui/
  Button.tsx
  Card.tsx
  Input.tsx
  Select.tsx
  Stepper.tsx
  Alert.tsx
  LoadingState.tsx
```

Design rules:

- One primary CTA per screen.
- Customer-facing copy avoids planner/matrix jargon.
- Use large visual cards and clear hierarchy.
- Keep advanced technical details behind drawers or hidden states.
- Preserve accessibility basics: labels, focus states, keyboard navigation.

Acceptance:

- Core UI components are reusable.
- Landing and first journey screen use shared components.

### Step 4: Landing Screen

Route:

```text
/
```

Responsibilities:

- Explain value proposition.
- Show example output preview.
- Start self-serve project.
- Optional advisor CTA.

API calls:

- `POST /api/projects` when user clicks primary CTA.
- `POST /api/events` for landing/session events.

UX requirements:

- No long form.
- No technical terms.
- Clear primary CTA: Start my protection plan.

Acceptance:

- Clicking CTA creates project and navigates to `/plan/{projectId}`.

### Step 5: Plan Journey Shell

Route:

```text
/plan/[projectId]
```

Responsibilities:

- Load project state.
- Route user to correct step based on `project.status` and available data.
- Render progress/stepper.
- Preserve resume behavior.

API calls:

- `GET /api/projects/{project_id}`

Rules:

- The backend state is source of truth.
- Frontend can keep local UI state, but not business state.
- If project cannot load, show recoverable error.

Acceptance:

- Existing project resumes at the right step.

### Step 6: Soft Qualification Component

Component:

```text
apps/web/components/journey/QualificationStep.tsx
```

Fields:

- Property type.
- Occupancy/use.
- Main objective.
- Approximate city/area.

API calls:

- `PATCH /api/projects/{project_id}/qualification`
- `POST /api/events`

Acceptance:

- User can save qualification and move to upload.
- Project status becomes `qualified`.

### Step 7: Floorplan Upload Component

Component:

```text
apps/web/components/upload/FloorplanUploadStep.tsx
```

Responsibilities:

- Drag/drop file.
- Show allowed formats.
- Show good/bad examples.
- Validate obvious file issues client-side for speed.
- Submit file to API.

API calls:

- `POST /api/projects/{project_id}/floorplan-uploads`
- `POST /api/events`

Rules:

- Backend validation remains authoritative.
- Do not start planner run if upload validation fails.

Acceptance:

- Valid file uploads and moves to analysis.
- Invalid file shows friendly error.

### Step 8: Analysis Progress Component

Component:

```text
apps/web/components/journey/AnalysisProgressStep.tsx
```

Responsibilities:

- Start planner run if not already started.
- Poll planner run status.
- Show named phases and progress.
- Show uploaded floorplan thumbnail/preview when available.
- Handle processing failure.

API calls:

- `POST /api/projects/{project_id}/planner-runs`
- `GET /api/planner-runs/{planner_run_id}`
- `GET /api/projects/{project_id}` as needed.

Rules:

- Avoid infinite polling after terminal state.
- Failure copy should be human-friendly.
- Retry behavior should reuse uploaded file when possible.

Acceptance:

- Processing success moves to review.
- Processing failure shows retry/upload fallback.

### Step 9: Guided Review Component

Component:

```text
apps/web/components/review/GuidedReviewStep.tsx
```

Responsibilities:

- Load review state.
- Show uploaded/original preview and detected plan preview.
- Let user place/confirm main entrance.
- Let user place/confirm electrical board.
- Autosave draft.
- Approve review.
- Hide expert correction tools initially.

API calls:

- `GET /api/projects/{project_id}/review`
- `PATCH /api/projects/{project_id}/review`
- `POST /api/projects/{project_id}/review/approve`
- `POST /api/events`

UX rules:

- Default task is confirmation, not matrix editing.
- Expert correction mode can exist if needed, but should not dominate first version.
- Validation errors should tell the user what action to take.

Acceptance:

- User can approve review.
- Blocking validation prevents approval with actionable error.

### Step 10: Risk Story Component

Component:

```text
apps/web/components/journey/RiskStoryStep.tsx
```

Responsibilities:

- Generate or fetch risk diagnosis.
- Show risk overlay.
- Explain risk in homeowner language.
- Move user to proposal.

API calls:

- `POST /api/projects/{project_id}/risk`
- `POST /api/events`

Acceptance:

- Risk overlay and summary display.
- User can continue to proposal.

### Step 11: Proposal Selection Component

Component:

```text
apps/web/components/proposal/ProposalSelectionStep.tsx
```

Responsibilities:

- Generate proposals if needed.
- List Basic, Recommended, Maximum.
- Show default recommended package.
- Show overlay/device counts.
- Let user select one package.

API calls:

- `POST /api/projects/{project_id}/proposals`
- `GET /api/projects/{project_id}/proposals`
- `POST /api/projects/{project_id}/proposal-selection`
- `POST /api/events`

Rules:

- Do not display raw planner warnings in main view.
- Technical detail drawer can be added later.
- Selection is persisted before pricing.

Acceptance:

- User selects package and moves to final kit price.

### Step 12: Final Kit Price Component

Component:

```text
apps/web/components/checkout/FinalKitPriceStep.tsx
```

Responsibilities:

- Create/fetch kit price snapshot.
- Show itemized line items.
- Show subtotal, tax, discount, total.
- Explain hardware-only scope if installation is separate.
- Start checkout.

API calls:

- `POST /api/projects/{project_id}/kit-price-snapshots`
- `GET /api/kit-price-snapshots/{snapshot_id}`
- `POST /api/events`

Rules:

- Display backend-provided cents values.
- Do not calculate totals client-side.
- If pricing blocked, show advisor/review fallback.

Acceptance:

- User sees final price and can continue to checkout.

### Step 13: Checkout Component

Component:

```text
apps/web/components/checkout/CheckoutStep.tsx
```

Responsibilities:

- Collect full name.
- Collect email.
- Collect phone/WhatsApp.
- Collect service address.
- Create checkout session.
- Redirect to provider checkout URL.

API calls:

- `POST /api/checkout-sessions`
- `POST /api/events`

Rules:

- Do not collect card details directly in custom UI.
- Do not send amount from frontend.
- Show privacy/payment reassurance.

Acceptance:

- Valid checkout form creates checkout session and redirects.
- Invalid form shows clear field errors.

### Step 14: Payment Return And Pending State

Routes:

```text
/checkout/return
/checkout/cancel
```

Responsibilities:

- On provider return, poll backend for checkout/order status.
- Show confirming payment state.
- Show retry path on cancel/failure.

API calls:

- `GET /api/checkout-sessions/{checkout_session_id}`
- `GET /api/projects/{project_id}/order` if available.

Rules:

- Do not trust return URL as payment proof.
- Show confirmation only after backend order exists.

Acceptance:

- Success return waits for backend order.
- Cancel return allows retry if snapshot valid.

### Step 15: Confirmation Screen

Route:

```text
/confirmation/[orderId]
```

Responsibilities:

- Show order number.
- Show paid amount.
- Show selected package.
- Show itemized kit.
- Show service address.
- Show confirmation email status.
- Explain next steps.

API calls:

- `GET /api/orders/{order_id}`

Acceptance:

- Paid order confirmation is clear.
- Email failure message is handled without alarming the customer unnecessarily.

### Step 16: Customer Event Instrumentation

Frontend should call events for:

- Landing started.
- Qualification completed.
- Upload started/submitted/failed.
- Processing started/succeeded/failed.
- Review entered/approved/blocked.
- Risk viewed.
- Proposal viewed/selected.
- Price viewed.
- Checkout started.
- Payment return/cancel.
- Confirmation viewed.

Rules:

- Event calls should not block UX.
- Avoid sensitive data in event payloads.

Acceptance:

- Important journey steps are measurable.

### Step 17: Frontend Error And Empty States

Required states:

- Project not found.
- Upload validation failed.
- Processing failed.
- Review approval blocked.
- Proposal generation failed.
- Pricing unavailable.
- Checkout session failed.
- Payment pending.
- Payment cancelled.
- Confirmation email failed.

Rules:

- Every state should tell the user what to do next.
- Critical failures should offer advisor/contact fallback.

Acceptance:

- No dead-end customer states in the self-serve journey.

### Step 18: Phase 7 Frontend Tests

Target:

```text
apps/web/tests/
```

Test types:

- Component tests for key forms.
- API client tests with mocked fetch.
- Journey tests with mocked API responses.

Minimum tests:

- Landing CTA creates project.
- Qualification submit.
- Upload success and failure.
- Analysis success and failure state.
- Proposal selection.
- Final kit price display.
- Checkout form submit.
- Confirmation render.

Acceptance:

- Tests prove customer journey states without real backend providers.

### Step 19: Phase 7 End-To-End Local Flow

Local happy path:

1. Start backend.
2. Start frontend.
3. Start project from landing.
4. Complete qualification.
5. Upload floorplan.
6. Process/analyze.
7. Approve review.
8. See risk.
9. Select proposal.
10. See final kit price.
11. Start checkout.
12. Complete test/manual payment.
13. See confirmation.

Acceptance:

- Self-serve flow works locally end-to-end with test adapters.

### Phase 7 Done Checklist

Phase 7 is complete only when:

- Next.js app exists.
- API client exists.
- Shared UI primitives exist.
- All 10 customer journey screens exist.
- Frontend consumes backend state instead of inventing business state.
- Final kit price is displayed from backend snapshot.
- Checkout redirects through backend-created session.
- Confirmation screen reads real order API.
- Key errors have recovery paths.
- Customer events are instrumented.
- Local end-to-end self-serve flow works.
- No admin/sales UI, real provider, object storage, or production hardening work leaked into Phase 7.

### Phase 7 Risk List

Main risks:

- Frontend duplicates backend rules.
- UI optimizes visuals before flow works.
- Checkout page implies payment success from redirect before webhook confirms order.
- Technical planner concepts leak into customer copy.
- Error states become dead ends.
- Price display becomes inconsistent with backend.

Mitigations:

- Backend remains source of truth.
- Build flow skeleton before visual polish.
- Confirmation requires backend order.
- Use product copy review for every screen.
- Define recovery path for each error state.
- Use only `kit_price_snapshot` values for money display.

## Phase 8 Implementation Checklist

Purpose: give the business a minimal sales/admin surface to manage paid orders, inspect projects, resend confirmation emails, update fulfillment status, and support sales-assisted projects without building a full CRM.

Phase 8 is operational visibility and manual follow-up. It should not add complex sales automation yet.

### Step 1: Admin Access Boundary

Goal:

- Protect sales/admin pages and endpoints from customer/self-serve access.

Backend requirements:

- `users.role` supports `sales` and `admin`.
- Admin/sales routes require authenticated user.
- Permission checks happen in backend services or route dependencies.

Frontend requirements:

- Admin routes live under:

```text
/admin
```

Rules:

- Phase 8 can start with simple admin auth if production auth is not ready, but the plan must not assume admin routes are public.
- Self-serve customer routes must not expose admin data.

Acceptance:

- Non-admin user cannot access admin order/project endpoints.
- Admin shell can load for authorized user.

### Step 2: Admin App Shell

Frontend structure:

```text
apps/web/app/admin/
  layout.tsx
  page.tsx
  orders/page.tsx
  orders/[orderId]/page.tsx
  projects/page.tsx
  projects/[projectId]/page.tsx
```

Admin navigation:

- Orders.
- Projects.
- Failed emails.
- Optional settings/catalog later.

Rules:

- Keep admin visually simple and functional.
- Do not mix customer journey components with admin actions unless they are read-only summaries.

Acceptance:

- Admin user can open dashboard and navigate to orders/projects.

### Step 3: Orders List

Route:

```text
/admin/orders
```

Backend endpoint:

- `GET /api/admin/orders`

Filters:

- Fulfillment status.
- Payment status.
- Confirmation email status.
- Date range.
- Selected package/security level.

Columns:

- Order number.
- Customer name.
- Customer phone/email.
- Property city/address summary.
- Selected package.
- Total paid.
- Payment status.
- Fulfillment status.
- Confirmation email status.
- Paid date.

Rules:

- Default sort: newest paid orders first.
- Failed confirmation emails should be visually obvious.
- Orders with `fulfillment_status = new` should be easy to find.

Acceptance:

- Sales can identify paid orders needing follow-up.

### Step 4: Order Detail

Route:

```text
/admin/orders/[orderId]
```

Backend endpoint:

- `GET /api/admin/orders/{order_id}`

Display:

- Order number.
- Payment status.
- Payment provider/reference.
- Total paid.
- Customer contact data.
- Property/service address.
- Selected proposal/package.
- Itemized kit line items.
- Floorplan/proposal/risk artifact links.
- Confirmation email attempts.
- Fulfillment status.
- Internal notes if added.

Actions:

- Update fulfillment status.
- Resend confirmation email.
- Open related project.
- Copy customer contact details.
- Copy/share proposal or order link if supported.

Rules:

- Do not allow editing paid line item prices after order creation.
- Do not allow silently changing selected proposal after payment.
- Any operational status change should be auditable.

Acceptance:

- Sales can understand what the customer bought and what to do next.

### Step 5: Fulfillment Status Workflow

Backend endpoint:

- `PATCH /api/admin/orders/{order_id}/fulfillment`

Statuses:

- `new`
- `sales_notified`
- `contacted`
- `scheduled`
- `completed`
- `cancelled`

Rules:

- Paid order starts at `new`.
- Updating status records timestamp and user if possible.
- Status change does not affect payment status.
- Refund/cancellation payment logic is out of Phase 8 unless required.

Acceptance:

- Admin can move an order through manual follow-up states.

### Step 6: Confirmation Email Management

Admin endpoints:

- `GET /api/orders/{order_id}/emails`
- `POST /api/orders/{order_id}/emails/order-confirmation`

Admin UI:

- Show email attempts.
- Show status: queued, sent, failed, bounced.
- Show sent timestamp.
- Show error message for failed attempts.
- Resend confirmation email.

Rules:

- Resend creates a new email attempt record.
- Resend should not create a new order.
- Failed email visibility is mandatory because order payment already happened.

Acceptance:

- Sales can identify and fix failed confirmation emails.

### Step 7: Projects List

Route:

```text
/admin/projects
```

Backend endpoint:

- `GET /api/admin/projects`

Filters:

- Project status.
- Entry context: self-serve or assisted sales.
- Created date.
- Has upload.
- Has proposal.
- Has checkout started.
- Has paid order.

Columns:

- Project ID/short code.
- Customer if known.
- Property summary.
- Status.
- Current step.
- Latest upload.
- Latest planner run status.
- Selected proposal.
- Paid order status if exists.
- Created date.

Rules:

- Projects are operational records, not just orders.
- Abandoned or failed projects can be useful for sales follow-up only if contact exists.

Acceptance:

- Sales/admin can inspect projects before and after payment.

### Step 8: Project Detail

Route:

```text
/admin/projects/[projectId]
```

Backend endpoint:

- `GET /api/admin/projects/{project_id}`

Display:

- Project status/current step.
- Customer/property data.
- Uploads.
- Planner runs.
- Artifacts.
- Review approval state.
- Risk artifact.
- Proposals by level.
- Selected proposal.
- Price snapshots.
- Checkout sessions.
- Order if paid.
- Events summary optional.

Actions:

- Open artifacts/previews.
- Open related order.
- Send checkout link if selected proposal and valid price snapshot exist.
- Retry failed email.
- Possibly mark project abandoned/cancelled.

Rules:

- Admin can inspect technical details that customer UI hides.
- Admin should not mutate planner artifacts directly.

Acceptance:

- Admin can debug/support a customer project without engineering.

### Step 9: Sales-Assisted Project Creation

Admin route:

```text
/admin/projects/new
```

Backend endpoint:

- `POST /api/admin/projects`

Fields:

- Customer full name.
- Email.
- Phone/WhatsApp.
- Property type.
- Approximate location or full address if known.
- Objective.

Behavior:

- Creates customer.
- Creates property.
- Creates project with `entry_context = assisted_sales`.
- Allows salesperson to continue into upload/review flow or send customer a link later.

Rules:

- Sales-assisted projects start with known customer identity.
- Same backend project/proposal/checkout tables are used.
- Do not build a separate sales-only planner.

Acceptance:

- Sales can create a project for a client and use the same process.

### Step 10: Sales-Assisted Checkout Link

Purpose:

- Let sales send a customer a checkout link after proposal/price is ready.

Backend behavior:

- Requires selected ready proposal.
- Requires valid price snapshot.
- Creates checkout session or checkout invitation.
- Sends checkout link email if email adapter supports it, or displays link for manual sharing.

Possible endpoint:

- `POST /api/admin/projects/{project_id}/checkout-link`

Rules:

- Checkout link must show final kit price and customer-facing purchase details.
- Customer payment still creates normal checkout session/order.
- Sales cannot change amount outside PricingService.

Acceptance:

- Sales can move assisted customer from proposal to payment without engineering.

### Step 11: Admin Events And Audit

Track admin actions:

- Fulfillment status changed.
- Confirmation email resent.
- Sales-assisted project created.
- Checkout link created/sent.
- Project cancelled/marked abandoned.

Rules:

- Admin actions should be auditable.
- If a dedicated audit table is not created in Phase 8, events can capture early admin audit data.
- Payment/order critical changes should prefer durable audit later.

Acceptance:

- Important admin actions are traceable.

### Step 12: Phase 8 Tests

Backend tests:

- Admin cannot access orders without auth.
- Admin can list orders.
- Admin can view order detail.
- Admin can update fulfillment status.
- Admin can list email attempts.
- Admin can resend confirmation email.
- Admin can create sales-assisted project.
- Admin can create/send checkout link when project is eligible.

Frontend tests:

- Orders list renders.
- Order detail renders.
- Fulfillment update action works with mocked API.
- Email resend action works with mocked API.
- Project list/detail renders.

Acceptance:

- Sales/admin workflow is testable without real payment/email provider.

### Phase 8 Done Checklist

Phase 8 is complete only when:

- Admin routes are protected.
- Orders list exists.
- Order detail exists.
- Fulfillment status can be updated.
- Confirmation email attempts are visible.
- Confirmation email can be resent.
- Projects list exists.
- Project detail exists.
- Sales-assisted project creation exists.
- Sales-assisted checkout link flow exists or is explicitly deferred with a reason.
- Tests cover core admin workflows.
- No full CRM, complex automation, refund system, catalog admin, or production provider work leaked into Phase 8.

### Phase 8 Risk List

Main risks:

- Building a CRM instead of a minimal operations console.
- Allowing admin to mutate paid order prices or selected proposals.
- Leaving paid orders invisible when email fails.
- Creating a sales-assisted path that diverges from self-serve data model.
- Exposing admin data to customer routes.

Mitigations:

- Keep Phase 8 focused on orders/projects/emails/fulfillment.
- Paid prices and line items are immutable.
- Email status is prominent in order/admin views.
- Sales-assisted flow reuses the same project/proposal/checkout/order tables.
- Enforce backend auth/role checks for admin endpoints.

## Phase 9 Implementation Checklist

Purpose: harden the product for a real customer pilot. Phase 9 replaces local/test infrastructure with production-ready storage, real payment/email providers, admin authentication, monitoring, backups, deployment configuration, and basic data/privacy operations.

Phase 9 should happen only after the local end-to-end self-serve and admin flows work with test adapters.

### Step 1: Production Environment Strategy

Define environments:

- `local`
- `staging`
- `production`

Required environment separation:

- Separate databases.
- Separate object storage buckets/prefixes.
- Separate payment provider credentials.
- Separate email provider credentials.
- Separate frontend URLs.
- Separate webhook secrets.

Rules:

- Never use production payment/email credentials in local dev.
- Staging must support end-to-end test checkout before production launch.
- Environment names should be explicit in config and logs.

Acceptance:

- App can boot with environment-specific config.
- Staging and production configs are documented.

### Step 2: Object Storage Adapter

Target:

```text
apps/api/app/adapters/storage/s3.py
```

Responsibilities:

- Save upload/artifact bytes to S3-compatible storage.
- Generate safe object keys.
- Generate signed URLs if needed.
- Read/check object metadata.

Storage providers:

- S3-compatible storage by default.
- Local storage remains for local/dev/testing.

Rules:

- DB stores storage URI/object key, not public raw bucket URLs.
- Customer-facing access should use signed URLs or proxied URLs if artifacts are private.
- Paid order artifacts must not be overwritten.
- Object keys should include project/run/artifact IDs.

Acceptance:

- Production/staging can store uploads and generated artifacts outside local filesystem.
- Existing artifact records work with object storage URIs.

### Step 3: Real Payment Provider Adapter

Target:

```text
apps/api/app/adapters/payments/<provider>.py
```

Provider selection:

- Still provider-agnostic at core.
- Add the first real adapter only after choosing provider operationally.

Adapter must implement:

- Create provider checkout session.
- Verify webhook signature.
- Map provider events to internal statuses.
- Return provider references for audit.

Rules:

- Keep payment SDK isolated inside adapter.
- Webhook signature verification is mandatory.
- Amount/currency validation remains in `OrderService`.
- Test mode must be validated in staging before production.

Acceptance:

- Real test payment in staging creates one paid order.
- Duplicate real webhook does not duplicate order.
- Failed/cancelled payment state is handled.

### Step 4: Real Email Provider Adapter

Target:

```text
apps/api/app/adapters/email/<provider>.py
```

Provider selection:

- Still provider-agnostic at core.
- Add first real adapter after business email/domain choice.

Adapter must support:

- Sending order confirmation.
- Sending checkout link if sales-assisted checkout link is enabled.
- Returning provider message ID.
- Reporting send failure.

Rules:

- Use verified sender/domain.
- Store email provider status.
- Do not include sensitive internal planner/debug data in customer emails.
- Failed email does not rollback paid order.

Acceptance:

- Staging sends test confirmation email.
- Failed email path is visible in admin.
- Resend works through provider adapter.

### Step 5: Admin Authentication And Authorization

Goal:

- Protect all admin/sales operations.

Options:

- Use external auth provider.
- Use simple internal auth only if scope remains small.

Minimum requirements:

- Admin/sales login.
- Role check for admin endpoints.
- Session/token expiration.
- Secure password or provider-based auth.
- No public access to admin APIs.

Rules:

- Customer self-serve checkout should not require account login.
- Admin auth must exist before real production pilot.
- Backend enforces role checks, not only frontend route guards.

Acceptance:

- Unauthenticated requests cannot access admin APIs.
- Sales/admin user can access allowed admin screens.

### Step 6: Deployment Architecture

Production services:

- `apps/web`: Next.js frontend.
- `apps/api`: FastAPI backend.
- Postgres database.
- Object storage.
- Payment provider.
- Email provider.
- Optional worker if processing is moved out of API request cycle.

Deployment rules:

- Frontend and backend can deploy independently.
- API must expose payment webhook endpoint publicly.
- Long-running planner processing should move to background worker if API request timeouts become a problem.
- Streamlit MVP should not be the customer-facing production app.

Acceptance:

- Staging deployment supports complete self-serve test flow.
- Production deployment checklist exists before first real customer.

### Step 7: Background Processing Decision

Evaluate whether planner runs can remain synchronous.

Move to background worker if:

- Processing exceeds hosting request timeout.
- Multiple users can trigger processing concurrently.
- Retry/cancel/recovery needs are important.
- API responsiveness suffers.

Worker responsibilities:

- Run planner processing.
- Update `planner_runs` status.
- Persist artifacts.
- Emit events/logs.

Rules:

- API contract does not change because Phase 3 already modeled planner runs as jobs.
- Frontend continues polling planner run status.

Acceptance:

- Either synchronous mode is proven safe for pilot, or background worker is implemented and tested.

### Step 8: Observability And Logging

Required logs:

- API request errors.
- Planner run failures.
- Payment webhook processing.
- Order creation.
- Email send failures.
- Admin fulfillment changes.

Required metrics/events:

- Upload success/failure.
- Processing duration/failure.
- Review approval rate.
- Proposal selection rate.
- Pricing failures.
- Checkout started.
- Payment success/failure.
- Email failure.

Rules:

- Do not log payment card data.
- Do not log raw floorplan file contents.
- Use request/project/order IDs in logs.

Acceptance:

- Production issues can be debugged without SSH/manual file inspection.
- Payment/order/email failures are visible.

### Step 9: Database Backup And Migration Discipline

Production DB requirements:

- Automated backups.
- Restore procedure documented.
- Migration process documented.
- Migrations tested in staging before production.

Rules:

- No direct production schema edits.
- No destructive migrations without backup and rollback plan.
- Price/order/payment migrations need extra review.

Acceptance:

- Backup schedule exists.
- Restore has been tested at least once before broader launch.
- Production migration checklist exists.

### Step 10: Data Retention And Privacy Operations

Data categories:

- Customer contact data.
- Property/service address.
- Uploaded floorplans.
- Generated planner artifacts.
- Payment provider references.
- Emails.
- Analytics events.

Minimum decisions:

- How long uploads/artifacts are retained.
- How customers can request deletion.
- Whether paid order records are retained for accounting/legal reasons.
- Who can access floorplan artifacts internally.

Customer-facing copy:

- Upload privacy note.
- Checkout/payment reassurance.
- Confirmation email support/contact.

Rules:

- Do not claim encryption/privacy behavior that is not actually implemented.
- Floorplans should not be public.
- Payment card data should never touch the app.

Acceptance:

- Basic privacy/data retention policy exists for pilot.
- Admin knows how to handle deletion/support requests.

### Step 11: Security Baseline

Minimum security work:

- CORS locked to known frontend domains.
- Admin endpoints require auth.
- Payment webhooks verify signatures.
- Upload file type/size limits enforced.
- Object storage private by default.
- Secrets stored in environment/secret manager, not repo.
- Error responses avoid leaking internals.

Rules:

- Do not store provider secrets in `.env` committed to git.
- Do not expose local artifact paths to customer UI.

Acceptance:

- Basic security checklist passes before production pilot.

### Step 12: Production Smoke Tests

Staging smoke test:

1. Create self-serve project.
2. Complete qualification.
3. Upload test floorplan.
4. Process planner run.
5. Approve review.
6. Generate risk/proposals.
7. Select proposal.
8. Generate price.
9. Complete provider test checkout.
10. Receive confirmation email.
11. See order in admin.
12. Update fulfillment status.

Production smoke test:

- Same flow with non-real/safe test path if provider supports it.
- At minimum verify app boot, admin auth, storage, DB, webhook endpoint, and email provider health.

Acceptance:

- Staging smoke passes before production.
- Production smoke checklist is documented.

### Step 13: Pilot Launch Criteria

Pilot can start only when:

- Customer journey works in production.
- Admin can see paid orders.
- Real payment provider works.
- Real email provider works.
- Upload/artifacts use object storage.
- Backups are enabled.
- Admin auth is enabled.
- Payment/order/email failures are visible.
- Support process exists.
- At least 5-10 internal/test floorplans have been run successfully.

Do not launch broadly until:

- Funnel metrics are reviewed.
- Real user friction is understood.
- Sales/admin confirms operational workflow works.

### Phase 9 Done Checklist

Phase 9 is complete only when:

- Environment strategy exists.
- Object storage adapter is implemented.
- Real payment provider adapter is implemented and tested.
- Real email provider adapter is implemented and tested.
- Admin auth is active.
- Deployment config exists for staging/production.
- Background processing decision is made and implemented if needed.
- Logs/monitoring cover critical flows.
- Database backups are enabled.
- Privacy/data retention decisions are documented.
- Security baseline passes.
- Staging smoke test passes.
- Pilot launch criteria are satisfied.

### Phase 9 Risk List

Main risks:

- Launching before payment/email failure visibility exists.
- Relying on local filesystem in production.
- Synchronous processing hitting hosting timeouts.
- Admin routes exposed without real auth.
- Payment webhooks misconfigured.
- Privacy copy promising more than the system actually does.
- No backup/restore practice before real orders.

Mitigations:

- Require staging smoke test.
- Use object storage before pilot.
- Keep planner run API job-based so worker migration is possible.
- Enforce backend admin auth.
- Test real provider webhook in staging.
- Review privacy copy against actual implementation.
- Test backup restore before broader launch.

## Plan Consistency And Traceability Audit

This section exists to prevent loose items. Every database entity must have a creation process, update process, read/display path, and phase ownership. If an entity has no process or UX/admin surface, it should be removed or deferred.

### Consistency Rules

- Every customer-facing field must be created by a screen, API request, or backend process.
- Every backend-only field must be created by a service, adapter, migration, seed script, or webhook.
- Every status field must have defined transitions.
- Every price field must be backend-owned and traceable to a price snapshot.
- Every artifact field must point to storage, not inline blobs.
- Every checkout/order field must be created from verified backend/payment-provider state, not frontend claims.
- Every admin-only field must have a Phase 8 or Phase 9 admin/process owner.
- If a field is reserved for future use but not needed now, mark it as deferred or remove it from early migrations.

### Entity Traceability

`users`

- Created by: admin/auth setup in Phase 8 or Phase 9.
- Updated by: admin auth/user management process.
- Read by: sales/admin endpoints and permission checks.
- UX/process owner: admin login and sales-assisted flow.
- Customer UX: not required for self-serve checkout v1.
- Consistency status: valid, but not needed for customer checkout. If Phase 1 wants minimal schema, this can be created early as foundational auth or deferred until admin auth.

`customers`

- Created by: checkout submission in Screen 9 or sales-assisted project creation.
- Updated by: checkout form edits, future admin/customer correction flow.
- Read by: checkout, confirmation, orders, admin order detail.
- UX/process owner: Checkout screen, Confirmation screen, Sales/Admin.
- Required before paid order: yes, because confirmation email needs customer email.
- Consistency status: valid.

`properties`

- Created by: Soft Qualification screen with approximate data, or checkout with full service address.
- Updated by: checkout address form, future admin correction.
- Read by: project resume, checkout, confirmation email, sales/admin.
- UX/process owner: Soft Qualification, Checkout, Sales/Admin.
- Required before paid order: full service address required.
- Consistency status: valid.

`projects`

- Created by: Landing/start CTA through `POST /api/projects`, or sales/admin project creation.
- Updated by: every journey step through service-owned status transitions.
- Read by: plan resume route, progress polling, admin project list.
- UX/process owner: all customer journey screens and sales-assisted flow.
- Required before upload: yes.
- Consistency status: valid.

`floorplan_uploads`

- Created by: Floorplan Upload screen.
- Updated by: upload validation process.
- Read by: Analysis Progress, Review, planner processing, admin/debug.
- UX/process owner: Upload screen and Analysis screen.
- Required before planner run: yes.
- Consistency status: valid.

`planner_runs`

- Created by: Analysis start endpoint after valid upload.
- Updated by: planner orchestrator status/progress/error handling.
- Read by: Analysis Progress screen and admin/debug.
- UX/process owner: Analysis Progress screen.
- Required before review: successful planner run required.
- Consistency status: valid.

`artifacts`

- Created by: upload service, planner run, review approval, risk generation, proposal generation, checkout snapshot if needed.
- Updated by: generally immutable; only metadata/status corrections if necessary.
- Read by: review UI, risk story, proposal UI, confirmation/admin.
- UX/process owner: every visual stage that displays files or generated outputs.
- Required before object storage: local adapter provides URIs in early phases.
- Consistency status: valid.

`reviews`

- Created by: Review screen when draft starts or first autosave occurs.
- Updated by: Guided Review autosave and approval.
- Read by: Review screen, risk generation, proposal generation, admin/debug.
- UX/process owner: Guided Floorplan Review.
- Required before risk/proposal: approved review required.
- Consistency status: valid.

`proposals`

- Created by: Proposal generation API after approved review.
- Updated by: proposal generation status or archive/stale process.
- Read by: Proposal Package Selection, Final Kit Price, checkout/order, admin/debug.
- UX/process owner: Proposal And Package Selection.
- Required before pricing: selected ready proposal required.
- Consistency status: valid.

`products`

- Created by: catalog seed script in Phase 5, future catalog admin.
- Updated by: future catalog admin or controlled seed/migration process.
- Read by: PricingService.
- UX/process owner: no customer UX; backend catalog process. Future admin catalog UI optional.
- Required before pricing: yes, every planner device type must map to active product.
- Consistency status: valid if seed script exists. Not loose because backend seed process completes it.

`price_catalog_items`

- Created by: catalog seed script in Phase 5, future catalog admin.
- Updated by: future catalog admin or controlled price update process.
- Read by: PricingService.
- UX/process owner: no customer UX; backend catalog/pricing process.
- Required before pricing: yes, every active product needs active price.
- Consistency status: valid if seed script exists. Mark seed/demo prices clearly until business prices are approved.

`kit_price_snapshots`

- Created by: Final Kit Price screen through pricing API.
- Updated by: checkout start, paid, expired, cancelled state transitions.
- Read by: Final Kit Price screen, Checkout, Orders, Confirmation.
- UX/process owner: Final Kit Price and Checkout.
- Required before checkout: yes.
- Consistency status: valid.

`kit_line_items`

- Created by: PricingService when snapshot is created.
- Updated by: immutable after snapshot creation.
- Read by: Final Kit Price, Checkout, Confirmation Email, Order Detail.
- UX/process owner: Final Kit Price, Checkout, Confirmation.
- Required before checkout: yes.
- Consistency status: valid.

`checkout_sessions`

- Created by: Checkout screen submission.
- Updated by: payment adapter and verified payment webhook.
- Read by: Checkout pending/cancel/success states, order creation, admin/debug.
- UX/process owner: Checkout and provider return handling.
- Required before paid order: yes.
- Consistency status: valid.

`orders`

- Created by: verified payment webhook only.
- Updated by: payment/refund events and sales/admin fulfillment status updates.
- Read by: Confirmation screen, confirmation email, Sales/Admin.
- UX/process owner: Confirmation screen and Sales/Admin.
- Required after payment: yes.
- Consistency status: valid.

`emails`

- Created by: order confirmation email process, checkout link process, sales notification process.
- Updated by: email adapter send result.
- Read by: Confirmation screen for customer email status and Sales/Admin for failures/resend.
- UX/process owner: Confirmation, Sales/Admin.
- Required after paid order: confirmation email required.
- Consistency status: valid.

`events`

- Created by: frontend event calls and backend service event hooks.
- Updated by: immutable.
- Read by: analytics queries/dashboard later.
- UX/process owner: no customer UX; product measurement process.
- Required for launch: strongly recommended, but not business state.
- Consistency status: valid as telemetry. It should never be required for core user journey.

### UX Coverage Audit

Landing screen covers:

- `projects` creation trigger.
- `events.session_started` / `project_started`.
- No required persistent customer data.

Soft Qualification screen covers:

- `properties.property_type`.
- `properties.occupancy_type`.
- `properties.objective`.
- `properties.city_area`.
- `projects.status = qualified`.
- Related qualification events.

Floorplan Upload screen covers:

- `floorplan_uploads`.
- Upload artifact.
- Upload validation events.

Analysis Progress screen covers:

- `planner_runs.status`.
- `planner_runs.phase`.
- `planner_runs.error_code`.
- `planner_runs.error_message`.
- Generated review artifacts.

Guided Floorplan Review screen covers:

- `reviews.status`.
- `reviews.main_entry_json`.
- `reviews.electric_board_json`.
- `reviews.struct_patch_json`.
- `reviews.validation_summary_json`.
- Approved review artifacts.

Risk Story screen covers:

- Risk overlay artifact.
- Risk summary returned by risk service.
- `projects.status = diagnosed`.

Proposal And Package Selection screen covers:

- `proposals`.
- Proposal artifacts.
- `projects.selected_proposal_id`.
- `projects.selected_security_level`.

Final Kit Price screen covers:

- `products` and `price_catalog_items` indirectly through PricingService.
- `kit_price_snapshots`.
- `kit_line_items`.
- Price expiration and checkout availability.

Checkout screen covers:

- `customers`.
- Full `properties` service address.
- `checkout_sessions`.
- Payment provider redirect/pending/cancel states.

Confirmation screen covers:

- `orders`.
- `kit_line_items`.
- `emails` confirmation status.
- Sales handoff status visibility.

Sales/Admin screens cover:

- `users` for access.
- Project list.
- Order list/detail.
- Fulfillment status.
- Confirmation email failures/resend.
- Sales-assisted checkout links.

### Process Coverage Audit

Backend services/processes cover:

- Project creation and status transitions: `ProjectService`.
- Upload validation/storage: `UploadService` and storage adapter.
- Planner execution/status: `PlannerRunService` and `PlannerOrchestrator`.
- Artifact registration: `ArtifactService`.
- Review validation/approval: `ReviewService`.
- Risk generation: `RiskService`.
- Proposal generation/selection: `ProposalService`.
- Product/price mapping: `PricingService`.
- Checkout session creation: `CheckoutService`.
- Payment verification/order creation: payment adapter and `OrderService`.
- Confirmation emails: email adapter and `EmailService`.
- Analytics: `EventService`.
- Sales/admin actions: admin services and routes.

### Field Ownership Audit

This audit maps field groups to the process that fills them. It is intentionally grouped by table to avoid every field becoming an orphan.

`users`

- `email`, `role`, `status`: created by admin/auth setup in Phase 8 or Phase 9.
- `created_at`, `updated_at`: database/service timestamps.
- UX owner: admin login and role-protected admin screens.
- No customer-facing dependency in v1 checkout.

`customers`

- `full_name`, `email`, `phone`, `preferred_contact_channel`: completed by Checkout screen or Sales-Assisted Project Creation.
- `source`: set by `ProjectService` or checkout flow based on `entry_context`.
- `user_id`: optional, filled only if customer accounts are added later.
- UX owner: Checkout, Confirmation, Admin Order Detail.

`properties`

- `property_type`, `occupancy_type`, `objective`, `city_area`: completed by Soft Qualification or Sales-Assisted Project Creation.
- Full address fields: completed by Checkout screen or Sales-Assisted Project Creation.
- UX owner: Qualification, Checkout, Admin Project/Order Detail.

`projects`

- `entry_context`: set by project creation, either self-serve or assisted sales.
- `status`, `current_step`: updated only by backend services during journey transitions.
- `selected_proposal_id`, `selected_security_level`: completed by Proposal Selection screen/API.
- `created_by_user_id`: completed by sales-assisted admin flow.
- UX owner: Plan Journey Shell, Admin Project Detail.

`floorplan_uploads`

- Filename/MIME/size/checksum/storage fields: completed by UploadService.
- `validation_status`, `validation_error`: completed by UploadService validation.
- UX owner: Floorplan Upload and Analysis Progress.

`planner_runs`

- `status`, `started_at`, `finished_at`, `duration_ms`, `error_code`, `error_message`: completed by PlannerRunService/PlannerOrchestrator.
- `pipeline_version`, `planner_version`: completed by backend config/planner wrapper.
- `workspace_prefix`: completed by planner workspace/storage process.
- UX owner: Analysis Progress, Admin Project Detail.

`artifacts`

- `kind`, `storage_uri`, `mime_type`, `checksum_sha256`, `metadata_json`: completed by UploadService, PlannerOrchestrator, ReviewService, RiskService, ProposalService, or Pricing/Checkout snapshot process.
- UX owner: Review, Risk, Proposal, Confirmation, Admin Project Detail.
- Rule: artifacts are referenced by URI; blobs are not stored in DB.

`reviews`

- Marker/correction fields: completed by Guided Review autosave and approval.
- `validation_summary_json`: completed by planner review validation.
- `approved_by_user_id`, `approved_at`: completed by ReviewService on approval.
- UX owner: Guided Review, Admin Project Detail.

`proposals`

- `security_level`, `planner_security_code`: completed by ProposalService.
- `status`, `device_counts_json`, `devices_json`, `summary_text`: completed by proposal generation.
- Artifact IDs: completed by ProposalService after artifact registration.
- UX owner: Proposal Selection, Final Kit Price, Admin Project Detail.

`products`

- SKU/name/device mapping fields: completed by seed script in Phase 5 or future catalog admin.
- `active`: completed by seed/catalog admin process.
- UX owner: no customer UX. Backend PricingService depends on it.

`price_catalog_items`

- Price/currency/effective fields: completed by seed script in Phase 5 or future catalog admin.
- UX owner: no customer UX. Backend PricingService depends on it.
- Rule: placeholder prices are dev/demo until business-approved.

`kit_price_snapshots`

- Money fields: completed only by PricingService.
- `status`, `expires_at`: completed by PricingService, CheckoutService, and OrderService transitions.
- UX owner: Final Kit Price, Checkout, Confirmation.
- Rule: frontend never sends or calculates these money fields.

`kit_line_items`

- Product/SKU/name/device/quantity/unit/subtotal fields: completed only by PricingService from proposal counts and price catalog.
- UX owner: Final Kit Price, Checkout, Confirmation Email, Admin Order Detail.
- Rule: line items are immutable after snapshot creation.

`checkout_sessions`

- Customer/property/snapshot links: completed by CheckoutService.
- Provider fields: completed by payment adapter.
- `status`: completed by CheckoutService and verified webhook handling.
- UX owner: Checkout, Payment Return/Pending, Admin Debug.

`orders`

- `order_number`, payment fields, proposal/snapshot links, total/currency: completed by OrderService after verified paid webhook.
- `fulfillment_status`: completed by OrderService initially, then Admin Fulfillment workflow.
- UX owner: Confirmation, Sales/Admin.
- Rule: no order is created from frontend redirect alone.

`emails`

- Email payload/status/provider fields: completed by EmailService and email adapter.
- `sent_at`, `error_message`: completed by email adapter result.
- UX owner: Confirmation email status, Admin Email Management.

`events`

- `event_name`, `properties_json`, `session_id`, optional project/customer links: completed by frontend event helper or backend service hooks.
- UX owner: no customer UI; product analytics process.
- Rule: analytics never replaces business state.

### Known Deferred Items

These are intentionally deferred, not loose:

- Real payment provider selection: covered by payment adapter, real provider added in Phase 9.
- Real email provider selection: covered by email adapter, real provider added in Phase 9.
- Object storage: local adapter first, S3-compatible adapter in Phase 9.
- Installation pricing: explicitly out of v1 checkout unless business changes scope.
- Discounts/coupons: fields exist as zero values; feature deferred.
- Tax calculation: fields exist as zero values; tax engine deferred until required.
- Product catalog admin UI: seed script covers v1; admin UI can be added after catalog operations need non-developer control.
- Full CRM: intentionally out of scope; Sales/Admin starts with order/project management only.
- Customer accounts: not required for first checkout; `users` supports admin/sales first.

### Final Consistency Review

Review result:

- Phase 1-9 implementation checklists are now present.
- The old broad phase summary was replaced by the authoritative Phase 0-9 reference.
- Each database entity has a creation process, update process, read/display path, and UX/process owner.
- Every customer-facing step has a corresponding backend API/process.
- Every money field is owned by backend pricing/order services.
- Every payment/order transition is owned by verified backend provider events.
- Every known deferred item has an owner or explicit reason for deferral.

Remaining plan status:

- The plan is coherent enough to begin Phase 1 implementation.
- Before Phase 1 coding, copy or move this plan into the repo if it should be versioned with the project.
- During implementation, update this plan only when a product or architecture decision changes.

## Implementation Ticket Backlog

Ticket format: each ticket has a goal and an OK test. If the OK test fails, the ticket is not done.

### Phase 1 Tickets

- P1-T01: Create `apps/api` skeleton. Goal: add API folder/app structure. OK test: `app.main:app` imports and Streamlit files are untouched.
- P1-T02: Add API dependencies. Goal: define minimal FastAPI/SQLAlchemy/Alembic/test dependencies. OK test: dependencies install without changing MVP requirements.
- P1-T03: Add settings module. Goal: centralize API config. OK test: settings load app env, DB URL, and CORS defaults.
- P1-T04: Add FastAPI app. Goal: create bootable backend app. OK test: app imports without DB connection.
- P1-T05: Add `/health`. Goal: expose health endpoint. OK test: API test returns `status=ok`.
- P1-T06: Add SQLAlchemy base/session. Goal: create DB base, engine, session factory. OK test: DB module imports and session factory can be created with test URL.
- P1-T07: Add foundational models. Goal: create `users`, `customers`, `properties`, `projects`, `events`. OK test: metadata contains all five tables.
- P1-T08: Configure Alembic. Goal: migrations can see SQLAlchemy metadata. OK test: `alembic current` runs.
- P1-T09: Create first migration. Goal: create foundational tables. OK test: `alembic upgrade head` succeeds.
- P1-T10: Add API test setup. Goal: run pytest for API. OK test: `pytest apps/api` passes.
- P1-T11: Document dev commands. Goal: record run/test/migrate commands. OK test: commands are executable by a developer.
- P1-T12: Phase guard. Goal: ensure no unrelated implementation leaked in. OK test: no planner/frontend/payment/email changes.

### Phase 2 Tickets

- P2-T01: Create `packages/planner` skeleton. Goal: add importable planner package. OK test: `import planner` works without Streamlit.
- P2-T02: Define planner contracts. Goal: add processing/review/risk/proposal/kit contracts. OK test: contracts import without FastAPI/DB/UI imports.
- P2-T03: Add planner errors. Goal: define planner-specific exceptions. OK test: wrappers can raise/catch typed errors.
- P2-T04: Add workspace wrapper. Goal: create local workspace abstraction. OK test: test creates expected workspace directories.
- P2-T05: Add artifact wrapper. Goal: wrap JSON/file/image artifact operations. OK test: test writes/reads JSON and copies file.
- P2-T06: Wrap processing. Goal: call current processing flow outside Streamlit. OK test: wrapper can be invoked with fake/minimal test inputs.
- P2-T07: Wrap review validation. Goal: return validation as data. OK test: fixture review bundle returns structured validation.
- P2-T08: Wrap review approval. Goal: approve review without UI. OK test: valid fixture creates approved output; invalid fixture returns blocking errors.
- P2-T09: Wrap risk generation. Goal: return risk summary/overlay contract. OK test: fake or fixture call returns expected fields.
- P2-T10: Wrap proposal generation. Goal: generate proposal contract for one level. OK test: returns devices, counts, proposal/report/overlay paths.
- P2-T11: Wrap kit generation. Goal: return kit summary from proposal. OK test: returns item names, quantities, purposes.
- P2-T12: Add planner smoke script. Goal: run planner flow outside Streamlit. OK test: script runs in fake/fixture mode.
- P2-T13: Add planner regression tests. Goal: protect deterministic planner behavior. OK test: `pytest tests/planner` passes without Roboflow.
- P2-T14: Add API planner orchestrator stub. Goal: connect API service to planner wrapper. OK test: service test runs with fake planner.
- P2-T15: Phase guard. Goal: ensure planner was wrapped, not rewritten. OK test: Streamlit still works conceptually.

### Phase 3 Tickets

- P3-T01: Add upload/run/artifact models. Goal: create Phase 3 tables. OK test: metadata has `floorplan_uploads`, `planner_runs`, `artifacts`.
- P3-T02: Add Phase 3 migration. Goal: migrate new tables. OK test: migration applies cleanly.
- P3-T03: Implement project creation. Goal: create anonymous self-serve project. OK test: project starts with `status=started`.
- P3-T04: Implement qualification save. Goal: save property context. OK test: project becomes `qualified`.
- P3-T05: Add project routes. Goal: expose create/get/qualification APIs. OK test: API tests pass for all three.
- P3-T06: Implement local storage adapter. Goal: save/read bytes locally. OK test: adapter round-trips bytes.
- P3-T07: Implement upload validation. Goal: validate file extension/empty file/checksum. OK test: valid files pass, unsupported files fail.
- P3-T08: Add upload route. Goal: accept multipart floorplan upload. OK test: valid upload returns upload ID.
- P3-T09: Implement planner run creation. Goal: create queued run from valid upload. OK test: run links to project/upload.
- P3-T10: Implement planner status updates. Goal: persist queued/running/succeeded/failed. OK test: transitions and errors are stored.
- P3-T11: Add planner run routes. Goal: start and poll runs. OK test: API can create and fetch run status.
- P3-T12: Implement artifact registration. Goal: persist artifact records. OK test: artifact row includes kind, URI, project/run.
- P3-T13: Add event endpoint. Goal: record Phase 3 funnel events. OK test: event API stores valid event.
- P3-T14: Add project resume shape. Goal: include upload/run/artifacts in project response. OK test: response contract test passes.
- P3-T15: Add project-upload-run integration test. Goal: prove Phase 3 flow. OK test: fake planner flow passes without Streamlit.

### Phase 4 Tickets

- P4-T01: Add review/proposal models. Goal: create Phase 4 tables. OK test: metadata includes relationships to project/run/artifacts.
- P4-T02: Add Phase 4 migration. Goal: migrate reviews/proposals and selected proposal FK. OK test: migration applies cleanly.
- P4-T03: Implement review load. Goal: load review bundle and draft. OK test: service returns review state.
- P4-T04: Implement review autosave. Goal: save markers/corrections. OK test: draft and validation summary update.
- P4-T05: Implement review approval. Goal: approve valid review. OK test: valid approval creates approved artifact; invalid approval blocks.
- P4-T06: Add review routes. Goal: expose load/autosave/approve. OK test: API tests cover success and blocked approval.
- P4-T07: Implement risk service. Goal: generate/fetch risk diagnosis. OK test: returns risk summary and artifact.
- P4-T08: Add risk route. Goal: expose risk generation. OK test: missing approved review fails clearly; valid request succeeds.
- P4-T09: Implement proposal generation. Goal: create proposals by security level. OK test: ready proposal has device counts.
- P4-T10: Implement proposal list. Goal: return customer-facing package cards. OK test: raw planner warnings excluded by default.
- P4-T11: Implement proposal selection. Goal: persist selected package. OK test: cannot select failed/foreign proposal.
- P4-T12: Add proposal routes. Goal: expose generate/list/select APIs. OK test: API tests pass.
- P4-T13: Add Phase 4 events. Goal: record review/risk/proposal events. OK test: event hooks/calls exist.
- P4-T14: Add review-risk-proposal integration test. Goal: reach selected proposal without Streamlit. OK test: fake/fixture flow passes.

### Phase 5 Tickets

- P5-T01: Add catalog/pricing models. Goal: create product, price, snapshot, line item tables. OK test: metadata includes all Phase 5 tables.
- P5-T02: Add Phase 5 migration. Goal: migrate pricing/catalog tables. OK test: migration applies cleanly.
- P5-T03: Add product seed. Goal: seed one product per planner device type. OK test: all device types have active products.
- P5-T04: Add price seed. Goal: seed dev/demo unit prices. OK test: every active product has active price.
- P5-T05: Implement product mapping. Goal: map planner device type to product. OK test: missing mapping returns pricing error.
- P5-T06: Implement active price lookup. Goal: resolve product price by currency/effective date. OK test: missing/duplicate price fails loudly.
- P5-T07: Implement snapshot creation. Goal: create immutable price snapshot. OK test: subtotal/total cents are correct.
- P5-T08: Implement line item creation. Goal: create SKU/name/quantity/unit/subtotal snapshots. OK test: line totals match expected cents.
- P5-T09: Implement snapshot expiration. Goal: block expired snapshots from checkout. OK test: expired snapshot is not checkout-eligible.
- P5-T10: Add pricing routes. Goal: expose create/get snapshot. OK test: API covers valid and invalid pricing.
- P5-T11: Add price response shape. Goal: power Final Kit Price screen. OK test: response includes line items, totals, currency, checkout availability.
- P5-T12: Add Phase 5 events. Goal: record pricing success/failure. OK test: pricing failure is measurable.
- P5-T13: Add pricing tests. Goal: prove selected proposal becomes final kit price. OK test: success and failure cases pass.

### Phase 6 Tickets

- P6-T01: Add checkout/order/email models. Goal: create Phase 6 tables. OK test: metadata includes checkout sessions, orders, emails.
- P6-T02: Add Phase 6 migration. Goal: migrate money-flow tables. OK test: migration applies cleanly.
- P6-T03: Define payment adapter. Goal: provider-agnostic payment protocol. OK test: services depend on interface only.
- P6-T04: Add manual payment adapter. Goal: fake checkout/webhook for local tests. OK test: unit test creates session and verifies fake webhook.
- P6-T05: Define email adapter. Goal: provider-agnostic email protocol. OK test: EmailService uses interface only.
- P6-T06: Add logging email adapter. Goal: simulate email send. OK test: adapter returns deterministic sent/failed result.
- P6-T07: Implement checkout service. Goal: validate snapshot/customer/address and create session. OK test: valid session created; expired snapshot fails.
- P6-T08: Add checkout route. Goal: expose checkout session creation. OK test: frontend amount cannot alter backend total.
- P6-T09: Add payment webhook route. Goal: verify event and call order service. OK test: invalid webhook rejected; valid fake event accepted.
- P6-T10: Implement idempotent order creation. Goal: paid webhook creates one order. OK test: duplicate webhook creates no duplicate.
- P6-T11: Implement payment failure handling. Goal: handle failed/cancelled/expired states. OK test: failed payment creates no order.
- P6-T12: Implement confirmation email. Goal: attempt email after paid order. OK test: paid order creates email attempt.
- P6-T13: Persist email failure. Goal: order stays paid if email fails. OK test: failed email stores error and order remains paid.
- P6-T14: Add order read route. Goal: power confirmation screen. OK test: response includes order, line items, total, email status.
- P6-T15: Add email list/resend routes. Goal: support admin email management. OK test: resend creates new email attempt.
- P6-T16: Add checkout status route. Goal: support return/cancel/pending screens. OK test: status changes after webhook.
- P6-T17: Add checkout/order/email integration tests. Goal: prove happy path and critical failures. OK test: paid, duplicate, mismatch, failed, email failure pass.

### Phase 7 Tickets

- P7-T01: Create Next.js app. Goal: add web app skeleton. OK test: app starts and renders landing placeholder.
- P7-T02: Add frontend API client. Goal: centralize API calls. OK test: mocked client calls succeed/fail predictably.
- P7-T03: Add UI primitives. Goal: shared button/card/input/select/stepper/alert/loading. OK test: primitives render.
- P7-T04: Build landing. Goal: create project from CTA. OK test: CTA navigates to `/plan/{projectId}`.
- P7-T05: Build plan shell. Goal: route by backend project state. OK test: mocked statuses render expected step.
- P7-T06: Build qualification step. Goal: collect property context. OK test: submit calls qualification API.
- P7-T07: Build upload step. Goal: upload floorplan. OK test: success/failure states render.
- P7-T08: Build analysis step. Goal: start/poll processing. OK test: success advances; failure recovers.
- P7-T09: Build guided review step. Goal: approve floorplan. OK test: blocked and successful approvals behave correctly.
- P7-T10: Build risk story. Goal: show risk overlay/summary. OK test: risk data renders.
- P7-T11: Build proposal selection. Goal: compare/select packages. OK test: selection API called.
- P7-T12: Build final kit price. Goal: show backend price snapshot. OK test: displayed cents match API.
- P7-T13: Build checkout step. Goal: collect customer/address and redirect. OK test: checkout URL used.
- P7-T14: Build return/cancel states. Goal: handle provider redirects safely. OK test: confirmation waits for backend order.
- P7-T15: Build confirmation. Goal: show paid order details. OK test: order response renders.
- P7-T16: Add frontend events. Goal: measure customer journey. OK test: event calls are non-blocking.
- P7-T17: Add error states. Goal: remove dead ends. OK test: each mocked failure has recovery action.
- P7-T18: Add local E2E happy path. Goal: prove self-serve journey. OK test: local flow reaches confirmation with test adapters.

### Phase 8 Tickets

- P8-T01: Add admin auth boundary. Goal: protect admin APIs/routes. OK test: unauthenticated access fails.
- P8-T02: Build admin shell. Goal: `/admin` layout/nav. OK test: authorized admin sees shell.
- P8-T03: Add admin orders API. Goal: list/filter paid orders. OK test: newest paid orders include email/fulfillment status.
- P8-T04: Build orders list. Goal: operational order queue. OK test: order rows render.
- P8-T05: Add admin order detail API. Goal: return complete order detail. OK test: response powers detail page.
- P8-T06: Build order detail. Goal: show customer/order/kit/email/artifacts. OK test: all core sections render.
- P8-T07: Add fulfillment update API. Goal: update fulfillment status. OK test: status change is persisted/audited.
- P8-T08: Build fulfillment UI. Goal: sales changes order status. OK test: UI updates after API success.
- P8-T09: Add email attempts/resend UI. Goal: fix failed emails. OK test: resend creates new attempt.
- P8-T10: Add admin projects API. Goal: list/filter projects. OK test: projects filter by status/context.
- P8-T11: Build projects list. Goal: inspect project pipeline. OK test: project rows render upload/run/proposal summary.
- P8-T12: Build project detail. Goal: debug/support a project. OK test: admin sees uploads, runs, artifacts, reviews, proposals, checkout/order.
- P8-T13: Add assisted project creation. Goal: sales creates known-customer project. OK test: creates customer, property, assisted project.
- P8-T14: Add assisted checkout link. Goal: sales shares checkout for priced proposal. OK test: eligible project creates link/session.
- P8-T15: Add admin tests. Goal: cover core admin workflows. OK test: backend/frontend admin tests pass.

### Phase 9 Tickets

- P9-T01: Define environment config. Goal: separate local/staging/production. OK test: app boots with staging-like config.
- P9-T02: Add S3-compatible storage adapter. Goal: production artifact storage. OK test: staging upload writes object.
- P9-T03: Add protected artifact access. Goal: private artifact display. OK test: UI can view allowed artifact without public bucket.
- P9-T04: Add real payment adapter. Goal: selected provider integration. OK test: staging test payment creates one order.
- P9-T05: Validate real webhooks. Goal: signature/idempotency. OK test: duplicate provider webhook creates one order.
- P9-T06: Add real email adapter. Goal: send real emails. OK test: staging confirmation email sends and stores provider ID.
- P9-T07: Add production admin auth. Goal: secure admin. OK test: unauthenticated production admin access fails.
- P9-T08: Decide background processing. Goal: avoid request timeouts. OK test: planner polling works in chosen mode.
- P9-T09: Add structured logging. Goal: debug critical flows. OK test: logs include project/order IDs and no sensitive payment data.
- P9-T10: Add backup/restore procedure. Goal: protect production DB. OK test: staging restore has been tested.
- P9-T11: Add privacy/data retention policy. Goal: align copy with actual handling. OK test: policy matches implementation.
- P9-T12: Add security baseline checks. Goal: CORS, secrets, uploads, auth, webhooks, private storage. OK test: checklist passes.
- P9-T13: Run staging smoke test. Goal: full staging validation. OK test: staging flow reaches paid order and admin follow-up.
- P9-T14: Run pilot checklist. Goal: confirm pilot readiness. OK test: all launch criteria pass or are explicitly blocked.

## Testing Gates

Planner tests:

- Existing unit tests remain green.
- Golden fixture tests for proposal JSON shape.
- Review approval tests.
- Proposal generation tests for Basic/Recommended/Maximum.

API tests:

- Project lifecycle.
- Upload validation.
- Planner run state transitions.
- Review approve validation.
- Proposal generation.
- Price snapshot calculation.
- Checkout session creation.
- Webhook idempotency.
- Order creation.
- Email failure does not rollback order.

Frontend tests:

- Landing to upload.
- Upload failure states.
- Processing success and failure states.
- Review confirmation path.
- Proposal level selection.
- Final price display.
- Checkout start.
- Confirmation screen.

End-to-end tests:

- Self-serve happy path: landing to paid order.
- Checkout cancelled path.
- Payment webhook repeated twice creates one order.
- Missing product mapping blocks checkout.
- Email failure surfaces in admin.

Manual review gates:

- Visual quality pass on every customer screen.
- Copy review for non-technical language.
- Sales review of order/admin workflow.
- Real floorplan pilot with at least 5-10 cases before launch.

## UX Strategy

The professional result should not be just prettier screens. It should make the user feel: “this understood my home, the recommendation is credible, the price is clear, and buying this kit is the natural next step.”

High-conversion screens:

- Landing: premium promise, concrete output preview, time expectation, trust proof.
- Qualification: 3-5 low-friction questions that personalize the journey.
- Upload: clear examples, drag/drop, instant suitability feedback.
- Analysis: progress with meaningful steps, not a spinner.
- Review: hide technical matrix complexity behind guided correction tasks.
- Risk Story: translate red zones into homeowner language.
- Proposal: compare Basic/Recommended/Maximum with visual plan overlay, device count, value framing.
- Checkout: final price, selected kit, payment, what happens next, sales/install scheduling.
- Confirmation: next steps, assigned contact, proposal summary, receipt.

Default UX decisions until changed:

- Checkout timing: instant online checkout after the final kit price is generated.
- Customer-facing language: English first, with copy/content structured so Spanish can be added later without redesigning the flow.
- Friction rule: do not block diagnosis or recommendation with a long form.
- Sales rule: sales/admin gets every paid order immediately, but does not need to approve the generated price before payment.

## Customer Journey Spec

### Screen 1: Landing

Goal: make the user believe the product can create a personalized protection plan from their floorplan.

Primary user question: “Is this worth my time?”

Primary CTA:

- Start my protection plan

Secondary actions:

- See example result.
- Talk to an advisor.

Content requirements:

- One strong hero promise: personalized home protection plan from a floorplan.
- Time expectation: around 5-7 minutes only if that remains true after the new flow.
- Output preview: risk map, recommended kit, final price.
- Trust proof: secure upload, expert-backed recommendation, no technical knowledge required.
- Do not mention matrix, Roboflow, planner, or pipeline.

Data captured:

- `session_started` event.
- Referrer/source if available.
- No user form yet.

Success condition:

- User clicks the primary CTA.

### Screen 2: Soft Qualification

Goal: personalize the flow and create early buying context without heavy friction.

Primary user question: “Will this fit my situation?”

Primary CTA:

- Continue to floorplan upload

Fields:

- Property type: house, apartment, small business, other.
- Occupancy/use: main residence, second home, rental, business.
- Main objective: prevent intrusion, protect family, protect valuables, upgrade existing alarm, not sure.
- Approximate location: city/area only at this stage.

Data captured:

- `property_intake` record.
- `qualification_completed` event.

Rules:

- Do not ask full address here.
- Do not ask budget here unless pricing strategy later requires it.
- Allow “not sure” options to avoid blocking non-technical users.

Success condition:

- User reaches upload with enough context to personalize copy and analytics.

### Screen 3: Floorplan Upload

Goal: get a usable floorplan with low anxiety.

Primary user question: “Do I have the right file?”

Primary CTA:

- Analyze my floorplan

Inputs:

- PDF, PNG, JPG, JPEG.

UI requirements:

- Drag/drop upload area.
- Good/bad examples.
- File validation before submit.
- Simple privacy note near upload.
- If PDF is supported, generate a preview in the new product. Do not repeat the current MVP limitation where PDF preview is missing during review.

Data captured:

- `floorplan_upload` row.
- Original filename, MIME type, file size, checksum.
- Object storage URI.
- Upload validation result.

Events:

- `floorplan_upload_started`.
- `floorplan_upload_validated`.
- `floorplan_upload_failed`.
- `floorplan_upload_submitted`.

Success condition:

- Upload stored durably and processing job created.

### Screen 4: Analysis Progress

Goal: keep confidence while the system processes the plan.

Primary user question: “Is it working?”

UI requirements:

- Show named phases, not a generic spinner.
- Show estimated wait if reliable.
- Keep the uploaded plan thumbnail visible.
- Show a fallback path if processing fails.

Processing phases:

- Reading floorplan.
- Detecting walls and openings.
- Preparing review.
- Building initial protection diagnosis.

Data captured:

- `planner_run` row.
- Processing status.
- Start/end timestamps.
- Error type if failed.
- Generated artifacts.

Events:

- `processing_started`.
- `processing_phase_changed`.
- `processing_succeeded`.
- `processing_failed`.

Success condition:

- User enters guided review with generated artifacts ready.

### Screen 5: Guided Floorplan Review

Goal: let the user confirm the plan without feeling like an engineer.

Primary user question: “Did the system understand my home?”

Primary CTA:

- Confirm floorplan

UX direction:

- Default mode should be confirmation, not editing.
- Show uploaded plan and detected plan side by side.
- Ask simple tasks first: confirm entrance, confirm electrical board, confirm main areas.
- Hide cell painting behind “Need to correct something?” or “Expert correction mode.”
- If confidence is high, allow user to continue with minimal correction.

Data captured:

- Review draft.
- Main entrance marker.
- Electrical board marker.
- Corrections if any.
- Approval snapshot.

Events:

- `review_entered`.
- `review_marker_placed`.
- `review_correction_started`.
- `review_correction_applied`.
- `review_confirmed`.
- `review_abandoned`.

Success condition:

- Approved floorplan snapshot exists and can be used for risk/proposal generation.

### Screen 6: Risk Story

Goal: create the “why buy” moment.

Primary user question: “What problem am I solving?”

Primary CTA:

- See recommended kit

UX requirements:

- Use homeowner language.
- Show risk overlay as the main visual.
- Explain exposed zones in terms of entrances, windows, circulation, and vulnerable areas.
- Avoid technical warnings unless user opens details.
- Reinforce that the recommendation is based on their specific floorplan.

Data captured:

- Risk artifact reference.
- Risk summary.

Events:

- `risk_viewed`.
- `risk_detail_opened`.
- `risk_to_proposal_clicked`.

Success condition:

- User clicks through to recommendation.

### Screen 7: Proposal And Package Selection

Goal: let the user compare protection levels and choose a package.

Primary user question: “Which option should I buy?”

Primary CTA:

- Continue with this kit

Package levels:

- Basic: essential coverage.
- Recommended: default selected, balanced protection.
- Maximum: strongest coverage.

UI requirements:

- Visual device overlay on the floorplan.
- Device counts and friendly names.
- Clear explanation of what changes between levels.
- Recommendation badge on the default level.
- No raw planner warnings in the main experience.
- Technical details only in an advanced drawer.

Data captured:

- `proposal` rows per generated level.
- Selected level.
- Device counts.
- Generated overlay/report artifacts.

Events:

- `proposal_viewed`.
- `proposal_level_changed`.
- `proposal_generated`.
- `proposal_package_selected`.

Success condition:

- User selects a package and moves to final kit pricing.

### Screen 8: Final Kit Price

Goal: make the price feel clear, justified, and connected to the selected protection plan.

Primary user question: “What am I paying for?”

Primary CTA:

- Checkout

Pricing rules:

- Default pricing source is device price catalog.
- Kit total is calculated from proposal device counts and active catalog prices.
- Hardware kit only unless installation pricing is explicitly added later.

UI requirements:

- Itemized kit list: device, purpose, quantity, unit price, subtotal.
- Total price.
- Selected package level.
- Floorplan/proposal thumbnail.
- “What happens after payment” explanation.
- If installation is separate, say that clearly before checkout.

Data captured:

- `kit_line_items`.
- Price snapshot.
- Currency.
- Catalog version or effective date.

Events:

- `kit_price_viewed`.
- `checkout_started`.

Success condition:

- Checkout session created.

### Screen 9: Checkout

Goal: complete payment with minimal distraction.

Primary user question: “Can I safely pay?”

Primary CTA:

- Pay final kit price

Fields:

- Full name.
- Email.
- Phone or WhatsApp.
- Property/service address.
- Payment details through payment provider.

Rules:

- Do not collect operational installation details here unless legally or commercially required.
- Use payment provider hosted checkout if it reduces compliance/security work.
- Store checkout session status even if payment is abandoned.

Data captured:

- Customer.
- Property.
- Checkout session.
- Payment provider IDs.
- Payment status.

Events:

- `checkout_form_started`.
- `checkout_payment_redirected`.
- `payment_succeeded`.
- `payment_failed`.
- `checkout_abandoned`.

Success condition:

- Paid order created.

### Screen 10: Confirmation

Goal: reduce post-payment anxiety and make the next step obvious.

Primary user question: “What happens now?”

Primary CTA:

- View order details

Secondary action:

- Contact support/advisor.

UI requirements:

- Order number.
- Payment confirmation.
- Selected package.
- Total paid.
- Summary of kit.
- Service address.
- Clear next-step timeline.
- Confirmation email sent status.

Data captured:

- `order` row.
- `email` row for confirmation email.
- Sales handoff status.

Events:

- `order_confirmed_viewed`.
- `confirmation_email_sent`.
- `sales_handoff_created`.

Success condition:

- Customer sees confirmation and sales/admin can act on the order.

## Sales-Assisted Journey

The sales-assisted mode reuses the same journey, but starts from a sales/admin context.

Sales capabilities:

- Create customer/project manually.
- Upload floorplan on behalf of customer.
- Resume incomplete projects.
- Review generated proposal.
- Adjust or approve package if manual override is later allowed.
- Send checkout link to customer.
- See paid order and confirmation email status.

Customer-facing checkout link:

- Shows selected kit, final price, and payment form.
- Does not expose internal planner/admin controls.
- Creates the same `checkout_session` and `order` records as self-serve checkout.

## Journey Gates

Hard gates:

- Cannot process without upload.
- Cannot generate proposal without approved review.
- Cannot checkout without selected package and price snapshot.
- Cannot create paid order without confirmed payment provider success.

Soft gates:

- Customer identity can be anonymous until checkout.
- Contact info can be requested earlier only if needed to save/resume the plan.
- Sales-assisted projects can start with customer identity before upload.

## Implementation Phase Reference

The detailed execution plan is the Phase 0-9 migration sequence above. Any older broad phase summary is intentionally superseded by that sequence.

Current authoritative order:

- Phase 0: Planning Freeze.
- Phase 1: Backend Skeleton.
- Phase 2: Planner Package Boundary.
- Phase 3: Project And Upload APIs.
- Phase 4: Review, Risk, Proposal APIs.
- Phase 5: Pricing And Catalog.
- Phase 6: Checkout, Orders, Email.
- Phase 7: Frontend Customer Journey.
- Phase 8: Sales/Admin.
- Phase 9: Production Hardening.

Do not use any alternate phase numbering during implementation.

## Acceptance Criteria

This stage is successful when:

- A real customer can start from landing page, upload a floorplan, receive a proposal, see the final kit price, pay online, and receive a confirmation email.
- Every process has durable data in Postgres and artifacts in object storage.
- Sales can see and act on paid orders without asking engineering.
- Funnel drop-off is measurable by step.
- The existing Python planner remains testable and reusable outside the UI.
- Streamlit is no longer the customer-facing product, but can remain as an internal/debug tool during transition.