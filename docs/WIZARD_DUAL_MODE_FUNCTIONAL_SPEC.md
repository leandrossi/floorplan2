# Floorplan2 Dual-Mode Wizard Functional Specification

## Problem Statement

Floorplan2 currently supports a guided planning journey that moves from home qualification to floorplan upload, plan validation, risk diagnosis, proposal selection, final kit price, checkout, and confirmation.

The next product improvement is to make the wizard adapt to two distinct user contexts:

- `self_serve`, shown in the UI as "cliente final": a homeowner or final buyer who needs more explanation, trust-building, examples, and step-by-step guidance.
- `assisted_sales`, shown in the UI as "vendedor de alarmas": a salesperson or alarm-company operator who repeats the process often and needs speed, shortcuts, resumability, and commercial handoff tools.

The core planning pipeline, proposal generation, pricing, checkout, and order records should remain shared. The experience, copy, navigation, data timing, and visual guidance should change by mode.

## Facts From Current Product

- The existing web journey has these step ids: `qualification`, `upload`, `plan-validation`, `main-entry`, `electric-board`, `risk`, `proposals`, `price`, `checkout`, `confirmation`.
- Target functional journey should add a room naming step after plan identification and replace the "electrical board" step with "Donde ponemos el panel de alarmas".
- The target journey should become: `qualification`, `upload`, `plan-validation`, `room-naming`, `main-entry`, `alarm-panel-location`, `risk`, `proposals`, `price`, `checkout`, `confirmation`.
- Project state already includes `entry_context`, with documented contexts `self_serve` and `assisted_sales`.
- Current frontend self-serve project creation sends `entry_context: "self_serve"`.
- Admin APIs already include assisted project creation and checkout-session creation that can be reused for assisted final proposal email.
- Review approval requires a valid review state; proposal generation requires approved review; checkout requires selected proposal and valid price snapshot.

## Assumptions

- "Cliente final" maps to `self_serve`.
- "Vendedor de alarmas" maps to `assisted_sales`.
- The same alarm planning engine is used for both modes.
- Sales users are authenticated through the existing admin/sales area or a future sales entry point.
- The first implementation should use GIFs or in-product animations for visual guidance. MP4/WebM video is out for v1 because of cost/production overhead. Static fallbacks and accessible text alternatives are required.
- The wizard must support both Spanish and English in v1.
- The existing technical step id `electric-board` may need a migration, alias, or replacement by `alarm-panel-location` during implementation.
- Router/electric proximity in v1 is confirmation-based and room-based: the alarm panel location must be in the same detected room as the router/electric access point, and the user or salesperson must confirm electric availability there.

## Users And Jobs

### Persona 1: Cliente Final

Profile:

- Homeowner, renter with permission, or final buyer evaluating an alarm kit.
- May not understand technical alarm terms, floorplan quality requirements, sensors, zones, or risk overlays.
- Uses the wizard once or a small number of times.

Primary jobs:

- Understand what information is needed and why.
- Upload a usable floorplan without feeling stuck.
- Validate the detected plan with confidence.
- Name detected rooms so the proposal uses language the user recognizes.
- Choose where the alarm panel should be installed based on router and electric access.
- Understand risk areas and why each device is recommended.
- Compare kit levels and choose a package.
- Pay or request next steps with clear expectations.

Success outcome:

- The user completes the journey without expert help and trusts the generated kit enough to continue to checkout or contact sales.

### Persona 2: Vendedor De Alarmas

Profile:

- Salesperson, integrator, alarm-company operator, or internal commercial user.
- Runs the wizard repeatedly for different customers.
- Already understands alarm concepts and wants fewer explanations.

Primary jobs:

- Create or resume a customer project quickly.
- Upload or replace a floorplan on behalf of a customer.
- Correct plan recognition efficiently.
- Name rooms quickly so device labels are customer-ready.
- Choose an alarm panel location that is feasible for router and electric connection.
- Review generated proposal and price.
- Send a checkout link or share a proposal with the customer.
- Track assisted projects by status.

Success outcome:

- The salesperson can produce a customer-ready proposal or checkout link with minimal repeated guidance and clear recovery when a plan needs correction.

## In Scope

- Add two distinct entry routes instead of a public mode chooser.
- Adapt the wizard by mode using `entry_context`.
- Define different guidance density, visual assets, default copy, data collection timing, navigation behavior, and CTA behavior per mode.
- Add client-final instructional graphics/GIFs for each confusing step.
- Add room naming after the floorplan is identified.
- Replace electrical board selection with alarm panel location selection.
- Generate customer-facing device names from room names.
- Add salesperson shortcuts, resumability, and repeated-use affordances.
- Define testable functional requirements, use cases, acceptance criteria, metrics, risks, and implementation decisions.

## Out Of Scope

- Rewriting the floorplan detection or alarm planning engine.
- Creating a full CRM.
- Customer accounts for self-serve users.
- Legal installation contracts and post-sale scheduling automation.
- Custom pricing negotiation workflows.
- Discounts and manual price overrides.
- Proposal-only sharing without final price.
- Salesperson per-user saved preferences.
- Payment provider replacement.

## Mode Parameters

| Parameter | Cliente final (`self_serve`) | Vendedor de alarmas (`assisted_sales`) |
| --- | --- | --- |
| Entry point | Dedicated public customer route, e.g. `/cliente-final` | Dedicated authenticated sales route, e.g. `/vendedor-alarmas` |
| Identity timing | Anonymous through plan/risk review; name and email required immediately before proposal and final price reveal | Assisted projects may start as drafts, but email and service address are required before final proposal/price email |
| Guidance density | High: every step has explanation, visual example, and plain-language copy | Low by default: compact panels, optional help drawer |
| Visual guidance | Required on every major step | Optional, collapsed by default after first use |
| Navigation | Linear with guardrails and one primary action per step | Allows backtracking and jumping to completed/eligible steps |
| Defaults | Conservative, trust-building defaults | Persisted salesperson preferences where allowed |
| Review tools | Guided checklist and explanations for each correction | Compact correction toolbar, keyboard-friendly repeated actions |
| Checkout CTA | Pay final proposal price including installation | Send final proposal and checkout link by email |
| Error messaging | Plain language, recovery-first | Precise status, retry, replace upload, and support/debug references |
| Analytics | Measures comprehension and drop-off | Measures throughput and repeated-use efficiency |

## Shared Functional Requirements

FR-001. The system must persist `entry_context` on every project as either `self_serve` or `assisted_sales`.

FR-002. Every wizard step must receive the active `entry_context` and render mode-specific copy, controls, and guidance.

FR-003. The same project status model must remain valid for both modes: `started`, `qualified`, `uploaded`, `processing`, `review`, `approved`, `diagnosed`, `proposal_ready`, `priced`, `checkout_started`, `paid`, plus failure or abandonment states.

FR-004. The system must block forward movement when required backend state is missing:

- Upload requires a valid project.
- Plan validation requires an active upload and planner run/review artifacts.
- Room naming, main entry marking, and alarm panel location require loaded review data.
- Review approval requires `approval_allowed = true`.
- Risk generation requires approved review.
- Proposal generation requires approved review.
- Price requires selected ready proposal.
- Checkout requires valid price snapshot and checkout availability.

FR-005. Existing events should include `entry_context` as an event property. New mode-specific events should not block the user journey if tracking fails.

FR-006. Both modes must support project resume by project id. The resumed screen must match current project status and selected `entry_context`.

FR-007. Both modes must display generated visual artifacts when available: upload preview, review preview, corrected preview, risk overlay, proposal overlay, and final kit summary.

FR-008. When a generated artifact is missing or failed, the UI must show a recoverable state with the next valid action.

FR-009. Both modes must use the same backend validation as the source of truth. The frontend may explain validation differently by mode but must not override approval rules.

FR-010. Both modes must be usable on desktop and mobile, but assisted sales may prioritize desktop/tablet workflows if confirmed by stakeholders.

FR-011. After the floorplan is identified, the system must show every detected room and require a user-facing room name for each room before proposal generation.

FR-012. Room names must be saved against stable room ids or room references, not only as free text, so device placement can later resolve the room for each device.

FR-013. Proposal device display names must be generated from device type and room name.

FR-014. The wizard must replace the electrical board marker with an alarm panel location marker labeled "Donde ponemos el panel de alarmas".

FR-015. The alarm panel location step must collect or confirm that the selected location is in the same room as router/electric access and has electric availability.

FR-016. If a device cannot be mapped to a named room, the proposal must flag it for review or use a clear fallback label that does not look like a confirmed room name.

FR-017. The public customer entry route and the sales entry route must be different URLs. The sales route must require an authenticated user with `sales` or `supervisor` role.

FR-018. The customer flow must capture lead data immediately before proposal and final price reveal. Required fields at that point are name and email. Service address is required before final price because installation is included.

FR-019. The final proposal and final price are one combined reveal. Proposal-only sharing without final price is not supported in v1.

FR-020. Vendedor mode must send the final proposal and checkout link by email only in v1.

FR-021. All customer-facing wizard copy must be available in Spanish and English.

## Business Rules

BR-001. The old "tablero electrico" selection is not part of the target customer journey. It is replaced by alarm panel placement.

BR-002. The alarm panel location must be selected based on router and electric connection availability.

BR-003. V1 uses a single router/electric access criterion. The alarm panel location must be in the same detected room as the router/electric access point, and the user or salesperson must confirm that electric connection is available there.

BR-004. The user cannot continue past alarm panel location unless the selected panel point is saved and the router/electric criterion is confirmed.

BR-005. Every detected room that can contain devices must have a non-empty customer-facing name before proposals are finalized.

BR-006. Duplicate room names are blocked in v1.

BR-007. Device labels use this format: `<device type display name> <room name>`.

BR-008. If more than one device of the same type is placed in the same room, append a number to each duplicate label: `PIR dormitorio 1`, `PIR dormitorio 2`.

BR-009. If only one device of that type is placed in that room, do not append a number: `PIR dormitorio`, `Magnetico cocina`.

BR-010. Numbering must be deterministic so a proposal reload does not change labels unless device placement or room names change.

BR-011. If a device is located on a door or window between two rooms, and one adjacent room already has a door/window device assignment, assign the device to the other adjacent room. If neither or both adjacent rooms already have such an assignment, choose the first adjacent room by deterministic room id order.

BR-012. If a device cannot be mapped to a named room, use the fallback room label `Other` in English and `Otro` in Spanish.

BR-013. Final price includes installation in v1.

BR-014. A paid customer cannot change the floorplan or package through the customer wizard in v1. Floorplan/package changes after payment are handled only in the administration area.

BR-015. Only users with `sales` or `supervisor` role can create assisted projects and checkout links.

## Cliente Final Functional Requirements

CF-FR-001. Cliente-final users enter through the dedicated customer URL. They should not need to choose between customer and seller modes inside the public flow.

CF-FR-002. Each major step must include:

- A plain-language title.
- One short explanation of the step outcome.
- One primary CTA.
- A visual example, GIF, or annotated graphic where the user must understand a spatial concept.
- A "why we ask this" or equivalent help detail when collecting personal/property data.

CF-FR-003. Qualification must ask only low-friction information needed to personalize the journey:

- Property type.
- Occupancy/use type.
- Protection objective.
- City/area or rough location.

CF-FR-004. Upload must explain accepted file types and quality requirements with "good" and "bad" examples.

CF-FR-005. Upload must show a preview before analysis starts when the browser supports local preview.

CF-FR-006. Processing must show the current phase in customer-friendly language, not raw technical logs.

CF-FR-007. Plan validation must guide the user through checking the detected floorplan before editing tools are introduced.

CF-FR-008. Room naming must show each detected room with an editable name, visual highlight, and examples such as "Dormitorio", "Cocina", "Living", "Garage", and "Pasillo".

CF-FR-009. Main entry marking must explain what counts as the main entry with a visual example.

CF-FR-010. Alarm panel location must explain that the panel should be placed in the same room as router/electric access and where electric connection is available.

CF-FR-011. Review correction must separate required fixes from optional warnings and explain the consequence of each unresolved issue.

CF-FR-012. Risk diagnosis must explain the risk overlay legend in non-technical terms and connect risk areas to common intrusion paths.

CF-FR-013. Proposal selection must explain Basic, Recommended, and Maximum using outcome language, not only device counts.

CF-FR-014. Proposal device lists must use room-based labels such as `PIR dormitorio` and `Magnetico cocina`.

CF-FR-015. The recommended proposal must be visually distinguished and include the reason it is recommended.

CF-FR-016. Before proposal and final price reveal, the flow must collect name, email, and service address using copy that frames the step as saving/sending the personalized proposal.

CF-FR-017. Final price must show itemized devices, installation included, total price, expiration if applicable, and what happens after purchase.

CF-FR-018. Checkout must reuse already collected contact/service-address data and collect only payment-required fields or final confirmation fields.

CF-FR-019. Confirmation must show order summary, selected package, installation included, contact email status, and next step timing.

CF-FR-020. Help assets must be pausable or replaceable with static alternatives when they animate automatically.

## Vendedor De Alarmas Functional Requirements

SA-FR-001. A salesperson or supervisor must be able to create an assisted project from the dedicated authenticated sales URL.

SA-FR-002. A salesperson may start an assisted project as a draft without complete customer email or full service address, but the final proposal/price email cannot be sent until email and service address are complete.

SA-FR-003. The assisted wizard must render compact step content by default, with instructional help collapsed behind an explicit help control.

SA-FR-004. The salesperson must be able to jump to any completed or backend-eligible step without repeating previous guidance.

SA-FR-005. The salesperson must be able to replace an uploaded floorplan before checkout if the current project is not paid.

SA-FR-006. Room naming must support fast entry, defaults, keyboard navigation, and bulk confirmation when detected room names are already acceptable.

SA-FR-007. Review tools must prioritize speed: visible save state, compact validation list, direct mark/edit actions, and clear approval blocker list.

SA-FR-008. Alarm panel location must make router/electric criteria visible without long instructional copy.

SA-FR-009. The proposal step must expose the customer-ready email action after a proposal is selected and priced:

- Send final proposal and checkout link by email.

SA-FR-010. The price step must show checkout eligibility and catalog/pricing blockers with enough detail for a salesperson or admin to act.

SA-FR-011. Assisted final-proposal email and checkout-session creation must create the same checkout/order records as self-serve checkout.

SA-FR-012. Sales users must see whether a project is missing customer email, phone, address, selected proposal, valid price snapshot, or checkout eligibility.

SA-FR-013. Assisted projects must be filterable by `entry_context = assisted_sales` in sales/admin project views.

SA-FR-014. Per-user saved preferences are out of scope for v1.

## Visual Guidance Requirements

VG-001. Cliente final mode must include visual guidance for:

- Understanding the customer wizard start.
- Understanding what floorplan to upload.
- Recognizing low-quality floorplans.
- Reviewing the detected floorplan versus the original.
- Naming detected rooms.
- Marking main entry.
- Choosing alarm panel location near router and electric connection.
- Understanding risk overlay colors.
- Understanding device placement on the proposal overlay.
- Understanding final price line items and next steps.

VG-002. Vendedor mode may reuse the same assets but must keep them collapsed by default after the first assisted project or when the salesperson chooses compact mode.

VG-003. Each visual asset must have:

- Purpose.
- Alt text.
- Static fallback if animated.
- File-weight target defined by frontend performance budget before implementation.
- Loading behavior that does not block the primary CTA.

VG-004. V1 visual guidance should use GIFs or in-product animations. MP4/WebM production is out of scope for v1.

VG-005. Asset size means the file weight of each visual asset. Product does not set a hard business limit for v1; engineering must optimize and lazy-load assets so the primary CTA and form interactions are not blocked.

VG-006. GIFs or animations must not autoplay with motion that cannot be paused.

## Use Cases

### UC-001: User Enters Through The Correct Route

Actor: Unauthenticated visitor or authenticated salesperson.

Preconditions:

- User opens either the dedicated customer route or the dedicated sales route.

Happy path:

1. If user opens the customer route, system creates or routes to a project with `entry_context = self_serve`.
2. If user opens the sales route, system requires an authenticated `sales` or `supervisor` user.
3. Authenticated sales/supervisor user creates or opens a project with `entry_context = assisted_sales`.
4. System renders the first eligible step for that route and mode.

Alternative paths:

- If an unauthenticated user opens the sales route, system routes to sales login.
- If a customer opens a resume link, system uses the stored project `entry_context`.

Acceptance criteria:

- New self-serve project stores `entry_context = self_serve`.
- New seller project stores `entry_context = assisted_sales`.
- The route-derived mode is visible in analytics events for the project.
- The first rendered step has mode-specific copy.

### UC-CF-001: Cliente Final Completes Qualification

Actor: Cliente final.

Preconditions:

- Project exists with `entry_context = self_serve`.

Happy path:

1. User answers property type, occupancy type, objective, and city/area.
2. System validates required fields.
3. System saves qualification.
4. System moves user to upload.

Alternative paths:

- User skips optional fields if allowed.
- User changes previous answers before upload.

Error paths:

- Required field missing: system identifies the field and keeps user on qualification.
- Save fails: system shows retry and does not discard entered answers.

Acceptance criteria:

- Qualification save produces project status `qualified`.
- The upload step becomes available after successful save.
- Copy explains why each field matters.

### UC-CF-002: Cliente Final Uploads A Floorplan With Guidance

Actor: Cliente final.

Preconditions:

- Project is qualified or otherwise eligible for upload.

Happy path:

1. System shows accepted formats and visual examples of good/bad floorplans.
2. User selects PNG, JPEG, or PDF.
3. System displays local preview where supported.
4. User confirms upload.
5. System uploads file and starts planner run.
6. System moves to plan validation when processing begins or review artifacts are ready.

Alternative paths:

- User selects the wrong file and replaces it before upload.
- PDF preview is unavailable locally; system still shows filename and upload readiness.

Error paths:

- Unsupported format: system blocks upload and explains accepted types.
- Upload fails: system offers retry.
- Planner run fails: system explains that analysis could not complete and gives retry/replace options.

Acceptance criteria:

- Upload cannot start without a selected file.
- After successful upload, `active_upload.floorplan_upload_id` exists.
- Planner run is started with the uploaded floorplan id.
- User never sees raw subprocess logs.

### UC-CF-003: Cliente Final Names Detected Rooms

Actor: Cliente final.

Preconditions:

- Review data exists and detected rooms are available.

Happy path:

1. System highlights each detected room on the floorplan.
2. System shows a suggested or placeholder name for each room.
3. User edits names until every detected room has a customer-facing name.
4. System validates that required room names are non-empty and not ambiguous.
5. System saves room names against the detected room references.
6. System moves user to main entry marking.

Alternative paths:

- User accepts generated/default room names if they are correct.
- User renames similar rooms with numbers, for example `Dormitorio 1` and `Dormitorio 2`.
- User reports a wrong/missing room detection and returns to plan correction if supported.

Error paths:

- Room data cannot load: system offers retry and support message.
- A room name is empty: system keeps user on room naming and highlights the room.
- Duplicate names are not allowed: system highlights duplicates and suggests numbered variants.

Acceptance criteria:

- Continue is disabled until every required detected room has a valid name.
- Saved room names persist after refresh.
- Proposal generation can access room names by room id/reference.
- Device label generation can use the saved room names.

### UC-CF-004: Cliente Final Reviews And Corrects Plan

Actor: Cliente final.

Preconditions:

- Review data or processing state exists.
- Required detected rooms are named, unless room naming is blocked by missing room data.

Happy path:

1. System shows original floorplan and detected/corrected plan side by side where possible.
2. System explains what the user should verify.
3. User checks walls, openings, rooms, and detected structure.
4. User marks main entry.
5. User selects where to place the alarm panel.
6. User confirms the alarm panel location is in the same room as router/electric access and has electric availability.
7. User applies required corrections if validation shows blockers.
8. System autosaves corrections.
9. System enables approval only when backend validation allows it.

Alternative paths:

- User does not know the best alarm panel location; system explains to choose a place in the same room as router/electric access with electric availability, or to ask the installer/salesperson.
- User returns to upload and replaces file before approval.

Error paths:

- Review bundle cannot load: system offers retry and support message.
- Autosave fails: system shows unsaved state and retry.
- Alarm panel location is missing: system blocks approval and explains the missing marker.
- Router/electric criteria are not confirmed: system blocks continue and explains what is required.
- Approval blocked: system lists exact blockers and affected cells when available.

Acceptance criteria:

- Approval button is disabled while `approval_allowed = false`.
- Blocking errors and warnings are visually distinct.
- Autosave state is visible.
- User can understand the next required action without reading technical labels.
- Alarm panel location is saved separately from old electrical board data.

### UC-CF-005: Cliente Final Understands Risk Diagnosis

Actor: Cliente final.

Preconditions:

- Approved review exists.

Happy path:

1. System generates or loads risk diagnosis.
2. System shows risk overlay and legend.
3. System explains why highlighted areas matter.
4. User continues to recommended kit.

Error paths:

- Risk generation fails: system shows retry and explains no payment is affected.
- Missing approved review: system routes back to validation.

Acceptance criteria:

- Risk step cannot proceed until risk data exists.
- Legend explains at least high and medium exposure in plain language.
- Risk generation event includes `entry_context`.

### UC-CF-006: Cliente Final Selects Proposal And Sees Price

Actor: Cliente final.

Preconditions:

- Approved review exists and proposals can be generated.
- Required detected rooms are named.
- Alarm panel location and router/electric access confirmation are saved.

Happy path:

1. System asks for customer name, email, and service address before revealing proposal and final price.
2. User completes the lead and address form.
3. System generates Basic, Recommended, and Maximum proposals.
4. System highlights Recommended by default.
5. User previews device placement, room-based device names, package explanation, and final price including installation.
6. User selects a proposal.
7. System creates price snapshot.
8. System shows itemized kit, installation-inclusive total, currency, and expiration.
9. User continues to checkout.

Alternative paths:

- User chooses Basic or Maximum instead of Recommended.
- User goes back to compare packages.
- User leaves after submitting lead data and before checkout; sales/admin can recover the lead and selected project context.

Error paths:

- Missing name, email, or service address: system blocks proposal/final price reveal and highlights required fields.
- Invalid email format: system keeps user on lead form and explains the correction.
- Proposal generation fails: system explains retry path.
- Selected proposal is stale or unavailable: system asks user to regenerate/select again.
- Missing price catalog mapping: system blocks checkout with clear message.

Acceptance criteria:

- Proposal and final price are not revealed until name, email, and service address are saved.
- Selected proposal id is persisted on the project.
- Device labels are unique within the proposal.
- A single device per type and room has no numeric suffix, for example `PIR dormitorio`.
- Multiple devices of the same type in one room are numbered, for example `Magnetico cocina 1` and `Magnetico cocina 2`.
- Price snapshot uses backend totals only.
- Total price explicitly includes installation.
- Checkout CTA is disabled when `checkout_available = false`.

### UC-CF-007: Cliente Final Checks Out And Receives Confirmation

Actor: Cliente final.

Preconditions:

- Valid price snapshot exists and checkout is available.
- Customer name, email, and service address have already been captured.

Happy path:

1. System shows selected proposal, final installation-inclusive price, and captured customer/service address summary.
2. User confirms details and completes any payment-required fields.
3. System creates checkout session.
4. User completes provider-hosted payment or manual demo checkout.
5. System records paid order.
6. System sends confirmation email.
7. Confirmation screen shows order and next steps.

Alternative paths:

- User abandons checkout and resumes later before expiration.
- Payment remains pending; system shows pending status.
- User edits customer or service address details before checkout; system refreshes eligibility and price if required.

Error paths:

- Missing customer or service address data: system routes user back to the pre-proposal lead/address step.
- Checkout session expired: system asks user to refresh price.
- Payment amount/currency mismatch: system marks checkout failed and does not create a paid order.
- Confirmation email fails: order remains paid and failure is visible to sales/admin.

Acceptance criteria:

- Frontend cannot submit custom amount or currency.
- Paid order includes selected proposal, line items, customer, property, and total.
- Paid order total includes installation.
- Confirmation email status is visible after payment.

### UC-SA-001: Vendedor Creates Assisted Project

Actor: Vendedor de alarmas or supervisor.

Preconditions:

- User is authenticated with `sales` or `supervisor` role.

Happy path:

1. Sales or supervisor user opens the dedicated sales wizard URL.
2. Sales user enters customer and property data available at the moment.
3. System creates customer/property/project with `entry_context = assisted_sales`.
4. System opens the wizard at upload or qualification depending missing data.

Alternative paths:

- Sales user starts a draft without customer email or full service address.
- Sales user links to an existing customer if customer search is available.

Error paths:

- Missing customer email or service address before proposal/final price email: system blocks sending and flags required fields.
- Authenticated user without `sales` or `supervisor` role: system denies access to assisted project creation.
- Duplicate customer detected: system prompts merge/select if this capability exists; otherwise records as separate lead.

Acceptance criteria:

- Assisted project is visible in admin/sales project list.
- Mode badge or context is visible to salesperson.
- Draft assisted projects can exist without complete email/address.
- Final proposal and checkout email cannot be sent until customer email and service address are complete.

### UC-SA-002: Vendedor Processes Floorplan Repeatedly

Actor: Vendedor de alarmas.

Preconditions:

- Assisted project exists.

Happy path:

1. Sales user uploads floorplan.
2. System starts processing.
3. Sales user reviews or confirms detected room names in compact mode.
4. Sales user reviews validation blockers in compact mode.
5. Sales user marks main entry, alarm panel location, and corrections.
6. Sales user confirms router/electric criteria for the alarm panel location.
7. System autosaves and enables approval when valid.
8. Sales user approves and generates risk/proposals.

Alternative paths:

- Sales user replaces floorplan before approval.
- Sales user opens full help for unusual floorplan.
- Sales user bulk-accepts generated room names and only edits exceptions.

Error paths:

- Planner fails: system shows retry, replace upload, and admin/support detail.
- Validation has blockers: system lists exact blockers and does not approve.

Acceptance criteria:

- Instructional panels are collapsed by default in assisted mode.
- Completed/eligible steps are navigable without re-reading previous guidance.
- Room naming supports quick keyboard-friendly editing.
- Save state and approval blockers remain visible.

### UC-SA-003: Vendedor Generates Proposal And Sends Final Price Email

Actor: Vendedor de alarmas or supervisor.

Preconditions:

- Assisted project has approved review and generated proposals.
- Customer email and service address are complete before sending.

Happy path:

1. Sales user reviews package options.
2. Sales user selects the appropriate proposal.
3. System creates or loads price snapshot.
4. System shows final price including installation.
5. Sales user sends final proposal and checkout link by email.
6. System records checkout session and email event.

Alternative paths:

- Sales user continues to checkout live with customer present.
- Sales user refreshes expired pricing before sending the email.

Error paths:

- Missing selected proposal: email action is disabled.
- Missing customer email or service address: system flags missing fields and blocks send.
- Price snapshot expired: system asks to refresh price before sending email.
- Email delivery fails: system keeps project eligible and records failure for sales/admin recovery.

Acceptance criteria:

- Email action is available only when project is checkout eligible.
- Link creation uses the same backend checkout session model as self-serve.
- Sales user can see whether email was sent and the current checkout status.
- Copy link, WhatsApp, discounts, manual price overrides, and proposal-only sharing are out of scope for V1.

### UC-SA-004: Vendedor Resumes Or Audits Assisted Project

Actor: Vendedor de alarmas.

Preconditions:

- Assisted projects exist in admin/sales area.

Happy path:

1. Sales user filters projects by assisted mode and status.
2. Sales user opens a project.
3. System resumes at current eligible step.
4. Sales user sees latest upload, planner status, review status, selected proposal, price, checkout session, and order state.

Error paths:

- Project has failed processing: system surfaces failure status and recovery action.
- Project has paid order: system prevents destructive edits to paid proposal/checkout records.

Acceptance criteria:

- Assisted projects are filterable by `entry_context`.
- Paid projects cannot replace the floorplan or alter selected proposal without an explicit future refund/revision flow.

## Acceptance Criteria By Step

### Route Entry

- Given a public user opens the customer URL, then the customer wizard starts with `entry_context = self_serve`.
- Given an unauthenticated user opens the sales URL, then the system routes to sales authentication or denies access.
- Given an authenticated `sales` or `supervisor` user opens the sales URL, then an `assisted_sales` project can be created.
- The public customer wizard does not show a chooser with both modes.

### Qualification

- Cliente final sees explanatory copy and no more than one primary CTA.
- Vendedor sees a compact form and can save customer/property details in one screen.
- Required fields show field-level errors and preserve entered values after failed save.

### Upload

- Cliente final sees good/bad visual examples before upload.
- Vendedor can collapse upload help and upload directly.
- Unsupported files are rejected before or during upload with a clear accepted-format message.
- Upload success starts planner processing exactly once for the selected upload.

### Processing

- Cliente final sees friendly phase labels and a progress/working state.
- Vendedor sees phase, retry/replace actions when eligible, and concise failure detail.
- Raw technical logs are not shown in customer-facing mode.

### Plan Validation

- Original and detected/corrected plan are visible when artifacts exist.
- Approval is impossible until backend validation allows it.
- Required blockers, warnings, and optional corrections are visually distinct.
- Autosave state is visible after edits.
- Once the plan is identified, the next customer-facing step is room naming.

### Room Naming

- Every detected room that can contain devices is visible and selectable.
- Each required room has a non-empty customer-facing name before the user can continue.
- Room names are saved against stable room ids/references.
- Duplicate room names are blocked and the system suggests numbered variants when useful.
- Vendedor mode supports compact editing and bulk confirmation.

### Main Entry

- Cliente final sees a visual example of a main entry.
- Vendedor sees a compact marking control.
- The selected point is saved to review state.

### Alarm Panel Location

- The screen title or primary label is "Donde ponemos el panel de alarmas".
- Cliente final sees explanation that the panel should be in the same room as router/electric access and have electric availability.
- Vendedor sees a compact marking control.
- The selected panel point is saved to review state or an equivalent project planning state.
- The user must confirm the single router/electric access criterion before continuing.
- Approval remains blocked if backend requires the marker and it is missing.

### Risk

- Risk generation requires approved review.
- Risk overlay and legend are shown when available.
- Failure state offers retry or routes back to review if approval is missing.

### Proposals

- User can compare available security levels.
- Recommended package is identifiable.
- Selecting a package persists selected proposal on project.
- Proposal device counts and placement visuals are visible when available.
- Proposal device names use the saved room names.
- Device labels are unique within each proposal.
- Repeated device type in the same room is numbered deterministically.

### Price

- Price is generated from selected proposal and backend catalog.
- Itemized line items, installation, total, currency, expiration, and checkout availability are shown.
- Checkout action is disabled when pricing is blocked.

### Checkout

- Cliente final sees payment-oriented copy and next-step expectations.
- Cliente final checkout reuses previously captured name, email, and service address.
- Vendedor sends the final proposal and checkout link by email only when using assisted flow.
- Checkout session creation requires valid project, price snapshot, customer, and property data.

### Confirmation

- Paid order summary is shown.
- Confirmation email status is shown or recoverable through sales/admin.
- Sales/admin can see paid order handoff.

## Non-Functional Requirements

NFR-001. All controls must be keyboard accessible.

NFR-002. Visual guidance must include alt text or nearby text equivalent.

NFR-003. Animated assets must be pausable, replaceable by static fallback, or activated only on user intent.

NFR-004. Guidance assets must be lazy-loaded so they do not block form interaction.

NFR-005. Customer-facing messages must avoid raw engine terms unless explained.

NFR-006. Sales-facing messages may include precise status and artifact names but should still include a human action.

NFR-007. Both modes must work on mobile widths without overlapping controls or hidden primary CTAs.

NFR-008. Event tracking failures must never block core wizard actions.

NFR-009. The backend remains the source of truth for workflow eligibility, validation, price, checkout, and payment state.

NFR-010. Room and device labels must remain readable on proposal, price, checkout, confirmation, email, and sales/admin views.

NFR-011. Room naming and device naming must be deterministic across reloads for the same approved plan and proposal.

## Success Metrics

Customer metrics:

- Customer URL entry to upload-start conversion rate.
- Lead/address capture completion rate before proposal reveal.
- Upload error rate by file type.
- Review approval completion rate.
- Average number of review correction attempts.
- Room naming completion rate.
- Average number of renamed rooms per project.
- Alarm panel location completion rate.
- Risk-to-proposal continuation rate.
- Proposal selection rate.
- Price-to-checkout-start rate.
- Checkout completion rate.
- Help asset open/view rate per step.
- Drop-off step and time-on-step.

Sales metrics:

- Assisted project creation count.
- Assisted upload-to-proposal completion rate.
- Median assisted project time from creation to proposal selected.
- Median assisted room naming time.
- Number of assisted projects blocked by missing alarm panel criteria.
- Median assisted project time from proposal selected to final proposal email sent.
- Number of projects blocked by missing customer/property data.
- Number of projects blocked by validation errors.
- Number of final proposal emails sent, opened where trackable, paid, expired, or abandoned.
- Repeat salesperson usage by user id.

Operational signals:

- Planner failure rate by upload file type.
- Missing artifact rate by artifact kind.
- Pricing blocker rate by missing product mapping.
- Installation pricing inclusion errors.
- Email failure rate after paid order.
- Assisted final proposal email failure rate.
- Paid order without sales/admin handoff count.

## Proposed Analytics Events

Add `entry_context`, `project_id`, and `step` where applicable.

- `wizard_route_entered`
- `wizard_step_viewed`
- `wizard_help_opened`
- `wizard_visual_asset_viewed`
- `qualification_saved`
- `floorplan_selected`
- `floorplan_uploaded`
- `planner_processing_started`
- `planner_processing_failed`
- `review_entered`
- `room_naming_entered`
- `room_name_saved`
- `room_naming_confirmed`
- `review_marker_placed`
- `alarm_panel_location_saved`
- `alarm_panel_criteria_confirmed`
- `review_correction_applied`
- `review_approved`
- `risk_generated`
- `lead_capture_viewed`
- `lead_capture_saved`
- `proposal_generated`
- `proposal_selected`
- `price_snapshot_created`
- `checkout_started`
- `assisted_project_created`
- `assisted_proposal_email_sent`
- `assisted_proposal_email_failed`

## Risks

- Too much guidance in cliente-final mode could slow confident users. Mitigation: keep one primary action visible and make deeper help expandable.
- Too little guidance in seller mode could hide important validation context. Mitigation: keep blockers and save state always visible.
- Animated assets could add performance and accessibility issues. Mitigation: lazy load, provide static fallback, and avoid forced autoplay.
- If business rules differ too much by mode, shared workflow could become inconsistent. Mitigation: keep backend state rules shared and vary presentation/actions.
- Sales users may need CRM-like features beyond wizard scope. Mitigation: restrict v1 to assisted project creation, resume, proposal, and final proposal email.
- Room detection may be imperfect, which can make room naming confusing. Mitigation: allow room correction/review before room names become final.
- Alarm panel feasibility depends on real router and electric access that may not be visible on the plan. Mitigation: V1 requires same-room router/electric access confirmation and installer/sales/admin validation can handle exceptions later.
- Asking for contact data before proposal reveal can reduce completion. Mitigation: ask only after plan/risk value is shown and frame the step as saving/sending a personalized final proposal.

## Final Product Decisions

1. Customer and seller flows use two different URLs. The public customer URL starts `self_serve`; the sales URL is gated to authenticated `sales` and `supervisor` users and starts `assisted_sales`.
2. Cliente final remains anonymous through plan upload, validation, room naming, alarm panel location, and risk review. Name, email, and service address are required immediately before proposal/final price reveal.
3. Assisted projects can start as drafts without customer email or full service address. Customer email and service address are required before final proposal/price email can be sent.
4. Proposal and final price are delivered together. Proposal-only sharing before final price is out of scope for V1.
5. Discounts and manual price overrides are out of scope for V1.
6. Spanish and English are required for V1 customer-facing and seller-facing wizard copy.
7. V1 visual guidance uses GIFs, in-product animations, and static annotated images where useful. MP4/WebM production is out of scope for V1.
8. Asset size means the file weight of each visual asset. Product does not define a hard limit for V1; frontend must optimize, lazy-load, and prevent assets from blocking primary actions.
9. Alarm panel location uses one router/electric access criterion. The chosen panel location must be in the same detected room as router/electric access, and the user or salesperson must confirm electric availability there. Meter distance and line-of-sight validation are out of scope for V1.
10. Router and electric board are not separate wizard markers in V1.
11. Duplicate room names are blocked.
12. Devices on doors/windows between two rooms are assigned to the other room when one adjacent room already has a same-opening assignment; otherwise they use the first adjacent room by deterministic room id order.
13. Devices that cannot be mapped to a named room use the fallback room label `Other` in English and `Otro` in Spanish.
14. Checkout price includes installation.
15. Paid customer floorplan or package changes are not handled in the customer wizard for V1. They must be handled through the administration area.
16. Seller mode sends final proposal and checkout link by email only in V1.
17. Salesperson per-user saved preferences are out of scope for V1.
18. `sales` and `supervisor` roles can create assisted projects and checkout links.

## Suggested Implementation Slices For Development

1. Add dedicated customer and sales routes plus route/project creation behavior.
2. Pass `entry_context` through wizard rendering and analytics.
3. Add `room-naming` after plan validation and persist room names by room id/reference.
4. Replace `electric-board` with `alarm-panel-location` or add a compatibility migration/alias.
5. Create mode-specific copy/content model for every current and new step.
6. Add cliente-final visual guidance assets and accessible fallbacks.
7. Add assisted-sales compact mode and navigation shortcuts.
8. Generate proposal device labels from device type plus room name, with deterministic duplicate numbering.
9. Add assisted final proposal email action to the proposal/price flow.
10. Add validation, failure, and blocker states per mode.
11. Add analytics events and dashboard-ready properties.
12. Add focused frontend tests for mode-specific behavior, room naming, panel criteria, and device labels.
13. Add end-to-end happy paths for `self_serve` and `assisted_sales`.
