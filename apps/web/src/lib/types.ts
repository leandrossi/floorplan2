export type UUID = string;

export type FloorplanSourceType = "upload" | "drawn" | "generated" | "template";

export type ProjectFloor = {
  floor_id: UUID;
  floor_index: number;
  label: string;
  source_type: FloorplanSourceType | null;
  status: string;
  is_main_floor: boolean;
  template_id: string | null;
  active_upload: UploadSummary | null;
  latest_planner_run: PlannerRunSummary | null;
  review_id: UUID | null;
};

export type Project = {
  project_id: UUID;
  status: string;
  current_step: string | null;
  entry_context: string;
  selected_proposal_id: UUID | null;
  selected_security_level: string | null;
  qualification: Qualification | null;
  floor_count: number;
  global_source_type: FloorplanSourceType | null;
  main_floor_index: number;
  floors: ProjectFloor[];
  active_floor_id: UUID | null;
  active_upload: UploadSummary | null;
  latest_planner_run: PlannerRunSummary | null;
  available_artifacts: ArtifactSummary[];
};

export type TemplateRoomMetadata = {
  room_type: string;
  label: string;
};

export type TemplateCandidate = {
  template_id: string;
  label: string;
  environment_counts: Record<string, number>;
  match_quality: "exact" | "very_close" | "close" | string;
  match_explanation: string;
  rank: number;
  preview_url: string | null;
  variant_index?: number | null;
  rooms_metadata?: Record<string, TemplateRoomMetadata> | null;
};

export type TemplateSearchResponse = {
  candidates: TemplateCandidate[];
  variants_expected: number;
  variants_returned: number;
  coverage_status: "full" | "partial" | "none" | string;
};

export type GeneratedFloorplanFormValues = {
  dormitorios: number;
  banos: number;
  cocina: number;
  living_comedor: number;
  lavadero: number;
  cochera: number;
  oficina_escritorio: number;
  otros: number;
};

export type GeneratedFloorplanSearchRequest = {
  floor_profiles: GeneratedFloorplanFormValues[];
};

export type GeneratedFloorplanCandidate = {
  candidate_id: UUID;
  rank: number;
  sample_id: string;
  preview_url: string | null;
  preview_urls: string[];
  sample_floor_count: number;
  environment_counts?: Record<string, number>;
  environment_counts_by_floor?: Record<string, number>[];
  match_quality: "exact" | "very_close" | "close";
  match_explanation?: string;
};

export type GeneratedFloorplanSearchResponse = {
  search_id: UUID;
  limit: number;
  total_candidates_found: number;
  variants_returned: number;
  coverage_status: "full" | "partial" | "similar" | "none";
  candidates: GeneratedFloorplanCandidate[];
};

export type Qualification = {
  property_type: string | null;
  occupancy_type: string | null;
  objective: string | null;
  city_area: string | null;
};

export type UploadSummary = {
  floorplan_upload_id: UUID;
  validation_status: string;
  original_filename: string;
  file_size_bytes: number;
  mime_type?: string | null;
  source_url?: string | null;
  preview_url: string | null;
};

export type PlannerRunSummary = {
  planner_run_id: UUID;
  status: string;
  phase: string | null;
  progress: number | null;
  pipeline_version: string | null;
  error_code: string | null;
  error_message: string | null;
};

export type CanvasPreset = "small" | "medium" | "large";

export type DrawnFloorplanGridResponse = {
  cell_size_m: number;
  grid_shape: [number, number];
  estimated_width_m: number;
  estimated_height_m: number;
  review_bundle_artifact_id: UUID | null;
  review_bundle_url: string | null;
};

export type PlannerRun = PlannerRunSummary & {
  project_id: UUID;
  started_at: string | null;
  finished_at: string | null;
  artifacts: ArtifactSummary[];
};

export type ArtifactSummary = {
  artifact_id: UUID;
  kind: string;
  url: string;
  mime_type: string | null;
};

export type Review = {
  review_id: UUID | null;
  project_id: UUID;
  floor_id?: UUID | null;
  planner_run_id: UUID | null;
  floorplan_source: "drawn" | "detected" | string;
  status: string;
  main_entry_json: number[] | null;
  alarm_panel_location_json: number[] | null;
  electric_board_json: number[] | null;
  alarm_panel_criteria_json: Record<string, unknown> | null;
  room_candidates: RoomCandidate[];
  room_names_json: Array<Record<string, unknown>> | null;
  struct_patch_json: Array<Record<string, number>>;
  validation: {
    blocking_errors: string[];
    warnings: string[];
    checklist: ReviewValidationItem[];
    field_errors?: Record<string, string[]>;
    error_cells?: number[][];
    warning_short_cells?: number[][];
    warning_long_cells?: number[][];
    approval_allowed: boolean;
  };
  artifacts: {
    review_bundle_artifact_id: UUID | null;
    review_bundle_url: string | null;
    review_preview_url: string | null;
    approved_artifact_id: UUID | null;
    corrected_preview_url: string | null;
  };
  approved_at: string | null;
};

export type RoomCandidate = {
  room_key: string;
  source: string;
  raw_id: number;
  required: boolean;
  name: string | null;
};

export type ReviewValidationItem = {
  id: string;
  label: string;
  ok: boolean;
  blocks_proposal: boolean;
  detail?: string | null;
};

export type Risk = {
  status: string;
  review_id: UUID;
  artifact_id: UUID | null;
  summary_text: string;
  risk_overlay_url: string | null;
  legend: Array<Record<string, unknown>>;
  details: string[];
  floor_risks?: FloorRiskEntry[];
};

export type FloorRiskEntry = {
  floor_id: UUID;
  floor_index: number;
  review_id: UUID;
  artifact_id: UUID | null;
  summary_text: string;
  risk_overlay_url: string | null;
  legend: Array<Record<string, unknown>>;
  details: string[];
};

export type Proposal = {
  proposal_id: UUID;
  security_level: string;
  label: string;
  status: string;
  summary_text: string | null;
  positioning_text: string | null;
  simple_explanation: string | null;
  device_counts: Record<string, number>;
  devices: ProposalDevice[];
  total_devices: number;
  grid_h: number;
  grid_w: number;
  overlay_url: string | null;
  is_recommended: boolean;
  is_selected: boolean;
};

export type ProposalDevice = {
  id?: string;
  type?: string;
  device_type?: string;
  label?: string;
  cell?: number[];
  room_id?: string | null;
  floor_id?: UUID | null;
  floor_index?: number | null;
  reasons?: string[];
};

export type ProposalList = {
  project_id: UUID;
  proposals: Proposal[];
};

export type KitLineItem = {
  sku: string;
  name: string;
  device_type: string;
  purpose: string | null;
  quantity: number;
  unit_price_cents: number;
  subtotal_cents: number;
};

export type KitPriceSnapshot = {
  kit_price_snapshot_id: UUID;
  project_id: UUID;
  proposal_id: UUID;
  status: string;
  selected_security_level: string;
  package_label: string;
  line_items: KitLineItem[];
  subtotal_cents: number;
  tax_cents: number;
  discount_cents: number;
  total_cents: number;
  currency: string;
  expires_at: string;
  checkout_available: boolean;
  blocking_reason: string | null;
};

export type CheckoutSession = {
  checkout_session_id: UUID;
  project_id: UUID;
  kit_price_snapshot_id: UUID;
  provider: string;
  provider_session_id: string;
  checkout_url: string;
  status: string;
  amount_cents: number;
  currency: string;
  expires_at: string;
};

export type SalesCheckoutLink = {
  checkout: CheckoutSession;
  delivery: {
    mode: "link_only";
    email_status: "not_sent";
  };
};

export type CheckoutStatus = {
  checkout_session_id: UUID;
  project_id: UUID;
  kit_price_snapshot_id: UUID;
  status: string;
  amount_cents: number;
  currency: string;
  provider: string;
  order_id: UUID | null;
  failure_reason: string | null;
};

export type Order = {
  order_id: UUID;
  order_number: string;
  project_id: UUID;
  checkout_session_id: UUID;
  payment_status: string;
  fulfillment_status: string;
  selected_security_level: string;
  line_items: KitLineItem[];
  total_cents: number;
  currency: string;
  email_status: string;
  customer: {
    full_name: string | null;
    email: string | null;
    phone: string | null;
  };
  property: {
    address_line1: string | null;
    address_line2: string | null;
    city: string | null;
    region: string | null;
    postal_code: string | null;
    country: string | null;
  };
  paid_at: string;
};

export type EmailAttempt = {
  email_id: UUID;
  order_id: UUID | null;
  kind: string;
  recipient_email: string;
  subject: string;
  provider: string;
  provider_message_id: string | null;
  status: string;
  error_message: string | null;
  sent_at: string | null;
  created_at: string;
};

export type AdminCustomer = {
  customer_id: UUID | null;
  full_name: string | null;
  email: string | null;
  phone: string | null;
  preferred_contact_channel: string | null;
  source: string | null;
};

export type AdminProperty = {
  property_id: UUID | null;
  property_type: string | null;
  occupancy_type: string | null;
  objective: string | null;
  city_area: string | null;
  address_line1: string | null;
  address_line2: string | null;
  city: string | null;
  region: string | null;
  postal_code: string | null;
  country: string | null;
};

export type AdminArtifact = {
  artifact_id: UUID;
  planner_run_id: UUID | null;
  kind: string;
  storage_uri: string;
  url: string;
  mime_type: string | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
};

export type AdminFloorplanLink = {
  artifact_id: UUID;
  label: string;
  kind: string;
  url: string;
  mime_type: string | null;
};

export type AdminOrderFloorplans = {
  source: "uploaded" | "manual";
  original: AdminFloorplanLink | null;
  matrix_preview: AdminFloorplanLink | null;
  risk_overlay: AdminFloorplanLink | null;
  corrected: AdminFloorplanLink | null;
  final_with_devices: AdminFloorplanLink | null;
};

export type AdminOrderPriceRevision = {
  price_revision_status: string;
  paid_total_cents: number;
  revised_total_cents: number;
  price_delta_cents: number;
  currency: string;
  line_items: KitLineItem[];
};

export type AdminOrderMatrix = {
  order_id: UUID;
  pipeline: "detected" | "drawn";
  can_edit: boolean;
  edit_blocked_reason: string | null;
  struct: number[][];
  rooms: number[][] | null;
  rooms_inferred: number[][] | null;
  grid_shape: number[] | null;
  struct_patch_json: Array<Record<string, number>>;
  main_entry_json: number[] | null;
  alarm_panel_location_json: number[] | null;
  validation: Record<string, unknown> | null;
  matrix_preview_url: string | null;
  planner_run_id: UUID | null;
};

export type AdminOrderMatrixCorrectResponse = {
  floorplans: AdminOrderFloorplans;
  price: AdminOrderPriceRevision;
};

export type AdminUpload = {
  floorplan_upload_id: UUID;
  original_filename: string;
  mime_type: string | null;
  file_size_bytes: number;
  validation_status: string;
  validation_error: string | null;
  storage_uri: string | null;
  preview_storage_uri: string | null;
  created_at: string;
};

export type AdminPlannerRun = {
  planner_run_id: UUID;
  floorplan_upload_id: UUID;
  status: string;
  phase: string | null;
  progress: number | null;
  pipeline_version: string | null;
  planner_version: string | null;
  error_code: string | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
  created_at: string;
};

export type AdminProposal = {
  proposal_id: UUID;
  planner_run_id: UUID;
  review_id: UUID;
  security_level: string;
  status: string;
  summary_text: string | null;
  device_counts: Record<string, number>;
  total_devices: number;
  overlay_artifact_id: UUID | null;
  proposal_artifact_id: UUID | null;
  report_artifact_id: UUID | null;
  error_message: string | null;
  created_at: string;
};

export type AdminReview = {
  review_id: UUID;
  planner_run_id: UUID;
  status: string;
  main_entry_json: number[] | null;
  alarm_panel_location_json: number[] | null;
  electric_board_json: number[] | null;
  alarm_panel_criteria_json: Record<string, unknown> | null;
  room_names_json: Array<Record<string, unknown>> | null;
  validation: Record<string, unknown> | null;
  approved_artifact_id: UUID | null;
  corrected_preview_artifact_id: UUID | null;
  approved_at: string | null;
  created_at: string;
};

export type AdminCheckoutSession = {
  checkout_session_id: UUID;
  kit_price_snapshot_id: UUID;
  status: string;
  checkout_url: string;
  amount_cents: number;
  currency: string;
  provider: string;
  provider_session_id: string;
  failure_reason: string | null;
  created_at: string;
};

export type AdminOrderSummary = {
  order_id: UUID;
  order_number: string;
  project_id: UUID;
  payment_status: string;
  fulfillment_status: string;
  selected_security_level: string;
  total_cents: number;
  currency: string;
  paid_at: string;
  customer: AdminCustomer;
  email_status: string;
  latest_email_error: string | null;
};

export type AdminOrderDetail = AdminOrderSummary & {
  checkout_session_id: UUID;
  proposal_id: UUID;
  kit_price_snapshot_id: UUID;
  payment_provider: string;
  payment_provider_reference: string;
  property: AdminProperty;
  line_items: KitLineItem[];
  paid_line_items: KitLineItem[];
  price_revision: AdminOrderPriceRevision;
  floorplans: AdminOrderFloorplans;
  artifacts: AdminArtifact[];
  email_attempts: EmailAttempt[];
};

export type AdminProjectSummary = {
  project_id: UUID;
  status: string;
  current_step: string | null;
  entry_context: string;
  selected_proposal_id: UUID | null;
  selected_security_level: string | null;
  created_at: string;
  updated_at: string;
  customer: AdminCustomer | null;
  property: AdminProperty | null;
  latest_upload: AdminUpload | null;
  latest_planner_run: AdminPlannerRun | null;
  proposal_count: number;
  latest_checkout_session: AdminCheckoutSession | null;
  order: AdminOrderSummary | null;
};

export type AdminProjectDetail = AdminProjectSummary & {
  uploads: AdminUpload[];
  planner_runs: AdminPlannerRun[];
  artifacts: AdminArtifact[];
  review: AdminReview | null;
  proposals: AdminProposal[];
  checkout_sessions: AdminCheckoutSession[];
  email_attempts: EmailAttempt[];
};

export type AdminCatalogPrice = {
  price_catalog_item_id: UUID;
  product_id: UUID;
  currency: string;
  unit_price_cents: number;
  effective_from: string;
  effective_to: string | null;
  active: boolean;
  created_at: string;
  updated_at: string;
};

export type AdminCatalogProduct = {
  product_id: UUID;
  sku: string;
  device_type: string;
  name: string;
  description: string | null;
  category: string;
  active: boolean;
  active_prices: AdminCatalogPrice[];
  latest_price: AdminCatalogPrice | null;
  catalog_status: string;
  created_at: string;
  updated_at: string;
};

export type AdminCatalogIssue = {
  severity: string;
  code: string;
  message: string;
  product_id: UUID | null;
  device_type: string | null;
};

export type AdminCatalog = {
  products: AdminCatalogProduct[];
  issues: AdminCatalogIssue[];
};

export type AdminFulfillmentOrder = AdminOrderSummary & {
  property: AdminProperty;
  line_items: KitLineItem[];
  checkout_session_id: UUID;
  kit_price_snapshot_id: UUID;
};
