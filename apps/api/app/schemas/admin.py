from __future__ import annotations

from datetime import datetime
from uuid import UUID

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.checkout import CheckoutCustomerInput, CheckoutPropertyInput, CheckoutSessionResponse
from app.schemas.orders import EmailResponse, OrderLineItemResponse


class AdminCustomerResponse(BaseModel):
    customer_id: UUID | None = None
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    preferred_contact_channel: str | None = None
    source: str | None = None


class AdminPropertyResponse(BaseModel):
    property_id: UUID | None = None
    property_type: str | None = None
    occupancy_type: str | None = None
    objective: str | None = None
    city_area: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    region: str | None = None
    postal_code: str | None = None
    country: str | None = None


class AdminArtifactResponse(BaseModel):
    artifact_id: UUID
    planner_run_id: UUID | None = None
    kind: str
    storage_uri: str
    url: str
    mime_type: str | None = None
    metadata: dict | None = None
    created_at: datetime


class AdminFloorplanLinkResponse(BaseModel):
    artifact_id: UUID
    label: str
    kind: str
    url: str
    mime_type: str | None = None


class AdminOrderFloorplansResponse(BaseModel):
    source: str = "uploaded"
    original: AdminFloorplanLinkResponse | None = None
    matrix_preview: AdminFloorplanLinkResponse | None = None
    risk_overlay: AdminFloorplanLinkResponse | None = None
    corrected: AdminFloorplanLinkResponse | None = None
    final_with_devices: AdminFloorplanLinkResponse | None = None


class AdminUploadResponse(BaseModel):
    floorplan_upload_id: UUID
    original_filename: str
    mime_type: str | None = None
    file_size_bytes: int
    validation_status: str
    validation_error: str | None = None
    storage_uri: str | None = None
    preview_storage_uri: str | None = None
    created_at: datetime


class AdminPlannerRunResponse(BaseModel):
    planner_run_id: UUID
    floorplan_upload_id: UUID
    status: str
    phase: str | None = None
    progress: float | None = None
    pipeline_version: str | None = None
    planner_version: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_ms: int | None = None
    created_at: datetime


class AdminProposalResponse(BaseModel):
    proposal_id: UUID
    planner_run_id: UUID
    review_id: UUID
    security_level: str
    status: str
    summary_text: str | None = None
    device_counts: dict[str, int] = Field(default_factory=dict)
    total_devices: int
    overlay_artifact_id: UUID | None = None
    proposal_artifact_id: UUID | None = None
    report_artifact_id: UUID | None = None
    error_message: str | None = None
    created_at: datetime


class AdminReviewResponse(BaseModel):
    review_id: UUID
    planner_run_id: UUID
    status: str
    main_entry_json: list[int] | None = None
    alarm_panel_location_json: list[int] | None = None
    electric_board_json: list[int] | None = None
    alarm_panel_criteria_json: dict | None = None
    room_names_json: list[dict] | None = None
    validation: dict | None = None
    approved_artifact_id: UUID | None = None
    corrected_preview_artifact_id: UUID | None = None
    approved_at: datetime | None = None
    created_at: datetime


class AdminCheckoutSessionSummary(BaseModel):
    checkout_session_id: UUID
    kit_price_snapshot_id: UUID
    status: str
    checkout_url: str
    amount_cents: int
    currency: str
    provider: str
    provider_session_id: str
    failure_reason: str | None = None
    created_at: datetime


class AdminOrderSummaryResponse(BaseModel):
    order_id: UUID
    order_number: str
    project_id: UUID
    payment_status: str
    fulfillment_status: str
    selected_security_level: str
    total_cents: int
    currency: str
    paid_at: datetime
    customer: AdminCustomerResponse
    email_status: str
    latest_email_error: str | None = None


class AdminOrderListResponse(BaseModel):
    orders: list[AdminOrderSummaryResponse] = Field(default_factory=list)


class AdminOrderPriceRevisionResponse(BaseModel):
    price_revision_status: str
    paid_total_cents: int
    revised_total_cents: int
    price_delta_cents: int
    currency: str
    line_items: list[OrderLineItemResponse] = Field(default_factory=list)


class AdminOrderDetailResponse(AdminOrderSummaryResponse):
    checkout_session_id: UUID
    proposal_id: UUID
    kit_price_snapshot_id: UUID
    payment_provider: str
    payment_provider_reference: str
    property: AdminPropertyResponse
    line_items: list[OrderLineItemResponse] = Field(default_factory=list)
    paid_line_items: list[OrderLineItemResponse] = Field(default_factory=list)
    price_revision: AdminOrderPriceRevisionResponse
    floorplans: AdminOrderFloorplansResponse = Field(default_factory=AdminOrderFloorplansResponse)
    artifacts: list[AdminArtifactResponse] = Field(default_factory=list)
    email_attempts: list[EmailResponse] = Field(default_factory=list)


class AdminOrderMatrixResponse(BaseModel):
    order_id: UUID
    pipeline: Literal["detected", "drawn"]
    can_edit: bool
    edit_blocked_reason: str | None = None
    struct: list[list[int]] = Field(default_factory=list)
    rooms: list[list[int]] | None = None
    rooms_inferred: list[list[int]] | None = None
    grid_shape: list[int] | None = None
    struct_patch_json: list[dict] = Field(default_factory=list)
    main_entry_json: list[int] | None = None
    alarm_panel_location_json: list[int] | None = None
    validation: dict | None = None
    matrix_preview_url: str | None = None
    planner_run_id: UUID | None = None


class AdminOrderMatrixCorrectRequest(BaseModel):
    pipeline: Literal["detected", "drawn"]
    struct_patch_json: list[dict] | None = None
    struct: list[list[int]] | None = None


class AdminOrderMatrixCorrectResponse(BaseModel):
    floorplans: AdminOrderFloorplansResponse
    price: AdminOrderPriceRevisionResponse


class AdminFulfillmentUpdateRequest(BaseModel):
    fulfillment_status: str = Field(min_length=1, max_length=32)


class AdminFulfillmentUpdateResponse(BaseModel):
    order_id: UUID
    previous_fulfillment_status: str
    fulfillment_status: str
    audit_event_id: UUID


class AdminProjectSummaryResponse(BaseModel):
    project_id: UUID
    status: str
    current_step: str | None = None
    entry_context: str
    selected_proposal_id: UUID | None = None
    selected_security_level: str | None = None
    created_at: datetime
    updated_at: datetime
    customer: AdminCustomerResponse | None = None
    property: AdminPropertyResponse | None = None
    latest_upload: AdminUploadResponse | None = None
    latest_planner_run: AdminPlannerRunResponse | None = None
    proposal_count: int
    latest_checkout_session: AdminCheckoutSessionSummary | None = None
    order: AdminOrderSummaryResponse | None = None


class AdminProjectListResponse(BaseModel):
    projects: list[AdminProjectSummaryResponse] = Field(default_factory=list)


class AdminProjectDetailResponse(AdminProjectSummaryResponse):
    uploads: list[AdminUploadResponse] = Field(default_factory=list)
    planner_runs: list[AdminPlannerRunResponse] = Field(default_factory=list)
    artifacts: list[AdminArtifactResponse] = Field(default_factory=list)
    review: AdminReviewResponse | None = None
    proposals: list[AdminProposalResponse] = Field(default_factory=list)
    checkout_sessions: list[AdminCheckoutSessionSummary] = Field(default_factory=list)
    email_attempts: list[EmailResponse] = Field(default_factory=list)


class AdminAssistedProjectCreateRequest(BaseModel):
    customer: CheckoutCustomerInput
    property: CheckoutPropertyInput
    property_type: str = Field(default="unknown", max_length=32)
    occupancy_type: str = Field(default="unknown", max_length=32)
    objective: str | None = Field(default=None, max_length=64)
    city_area: str | None = Field(default=None, max_length=255)


class AdminCheckoutLinkCreateRequest(BaseModel):
    kit_price_snapshot_id: UUID | None = None


class AdminCheckoutLinkResponse(BaseModel):
    checkout: CheckoutSessionResponse


class AdminCatalogPriceResponse(BaseModel):
    price_catalog_item_id: UUID
    product_id: UUID
    currency: str
    unit_price_cents: int
    effective_from: datetime
    effective_to: datetime | None = None
    active: bool
    created_at: datetime
    updated_at: datetime


class AdminCatalogProductResponse(BaseModel):
    product_id: UUID
    sku: str
    device_type: str
    name: str
    description: str | None = None
    category: str
    active: bool
    active_prices: list[AdminCatalogPriceResponse] = Field(default_factory=list)
    latest_price: AdminCatalogPriceResponse | None = None
    catalog_status: str
    created_at: datetime
    updated_at: datetime


class AdminCatalogIssueResponse(BaseModel):
    severity: str
    code: str
    message: str
    product_id: UUID | None = None
    device_type: str | None = None


class AdminCatalogResponse(BaseModel):
    products: list[AdminCatalogProductResponse] = Field(default_factory=list)
    issues: list[AdminCatalogIssueResponse] = Field(default_factory=list)


class AdminCatalogProductCreateRequest(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    device_type: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    category: str = Field(min_length=1, max_length=64)
    active: bool = True
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    unit_price_cents: int | None = Field(default=None, ge=0)


class AdminCatalogProductUpdateRequest(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    device_type: str | None = Field(default=None, min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    category: str | None = Field(default=None, min_length=1, max_length=64)
    active: bool | None = None


class AdminCatalogPriceCreateRequest(BaseModel):
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    unit_price_cents: int = Field(ge=0)
    effective_from: datetime | None = None


class AdminFulfillmentOrderResponse(AdminOrderSummaryResponse):
    property: AdminPropertyResponse
    line_items: list[OrderLineItemResponse] = Field(default_factory=list)
    checkout_session_id: UUID
    kit_price_snapshot_id: UUID


class AdminFulfillmentOrderListResponse(BaseModel):
    orders: list[AdminFulfillmentOrderResponse] = Field(default_factory=list)
