import type {
  AdminCatalog,
  AdminCatalogProduct,
  AdminFulfillmentOrder,
  AdminOrderDetail,
  AdminOrderMatrix,
  AdminOrderMatrixCorrectResponse,
  AdminOrderSummary,
  AdminProjectDetail,
  AdminProjectSummary,
  CheckoutSession,
  CheckoutStatus,
  EmailAttempt,
  KitPriceSnapshot,
  Order,
  CanvasPreset,
  DrawnFloorplanGridResponse,
  FloorRiskEntry,
  PlannerRun,
  Project,
  ProposalList,
  Review,
  Risk,
  SalesCheckoutLink,
  UUID,
} from "./types";
import type { SalesActor } from "./salesAuth";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly detail: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export type ApiClientOptions = {
  baseUrl?: string;
  fetcher?: typeof fetch;
};

type JsonBody = Record<string, unknown>;
export type EntryContext = "self_serve" | "assisted_sales";
type RequestAccess = { actor?: SalesActor | null; entryContext?: EntryContext | null };

export type AssistedProjectCreateBody = {
  customer: { full_name: string; email: string; phone?: string };
  property: {
    address_line1: string;
    address_line2?: string;
    city?: string;
    region?: string;
    postal_code?: string;
    country?: string;
  };
  property_type?: string;
  occupancy_type?: string;
  objective?: string;
  city_area?: string;
};

export class ApiClient {
  private readonly baseUrl: string;
  private readonly fetcher: typeof fetch;

  constructor(options: ApiClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api").replace(
      /\/$/,
      "",
    );
    this.fetcher = options.fetcher ?? defaultFetch();
  }

  createProject(): Promise<Project> {
    return this.request<Project>("/projects", {
      method: "POST",
      json: { entry_context: "self_serve" },
    });
  }

  getProject(projectId: UUID, access: RequestAccess = {}): Promise<Project> {
    return this.request<Project>(`/projects/${projectId}`, {
      headers: accessHeaders(access),
    });
  }

  updateQualification(projectId: UUID, body: JsonBody, access: RequestAccess = {}): Promise<Project> {
    return this.request<Project>(`/projects/${projectId}/qualification`, {
      method: "PATCH",
      json: body,
      headers: accessHeaders(access),
    });
  }

  setupFloors(
    projectId: UUID,
    body: { floor_count: number; main_floor_index?: number },
    access: RequestAccess = {},
  ): Promise<{ floor_count: number; global_source_type: string | null; main_floor_index: number; floors: Project["floors"] }> {
    return this.request(`/projects/${projectId}/floors`, {
      method: "PUT",
      json: body,
      headers: accessHeaders(access),
    });
  }

  setGlobalFloorSource(projectId: UUID, sourceType: string, access: RequestAccess = {}) {
    return this.request<{ floor_count: number; global_source_type: string | null; main_floor_index: number; floors: Project["floors"] }>(
      `/projects/${projectId}/floors/source`,
      {
        method: "PATCH",
        json: { source_type: sourceType },
        headers: accessHeaders(access),
      },
    );
  }

  uploadFloorplanForFloor(projectId: UUID, floorId: UUID, file: File, access: RequestAccess = {}) {
    const form = new FormData();
    form.append("file", file);
    return this.request<Project["active_upload"]>(`/projects/${projectId}/floors/${floorId}/floorplan-uploads`, {
      method: "POST",
      body: form,
      headers: accessHeaders(access),
    });
  }

  searchTemplateFloorplans(projectId: UUID, counts: Record<string, number>, access: RequestAccess = {}) {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(counts)) params.set(key, String(value));
    return this.request<import("./types").TemplateSearchResponse>(
      `/projects/${projectId}/template-floorplans?${params.toString()}`,
      { headers: accessHeaders(access) },
    );
  }

  selectTemplateForFloor(projectId: UUID, floorId: UUID, templateId: string, access: RequestAccess = {}) {
    return this.request<Project["floors"][number]>(`/projects/${projectId}/floors/${floorId}/template-floorplan`, {
      method: "POST",
      json: { template_id: templateId },
      headers: accessHeaders(access),
    });
  }

  searchFloorplanForFloor(
    projectId: UUID,
    floorId: UUID,
    body: import("./types").GeneratedFloorplanSearchRequest,
    access: RequestAccess = {},
  ) {
    return this.request<import("./types").GeneratedFloorplanSearchResponse>(
      `/projects/${projectId}/floors/${floorId}/generated-floorplans`,
      {
        method: "POST",
        json: body,
        headers: accessHeaders(access),
      },
    );
  }

  selectGeneratedFloorplan(
    projectId: UUID,
    floorId: UUID,
    candidateId: UUID,
    access: RequestAccess = {},
  ) {
    return this.request<Project["active_upload"]>(
      `/projects/${projectId}/floors/${floorId}/generated-floorplans/${candidateId}/select`,
      {
        method: "POST",
        headers: accessHeaders(access),
      },
    );
  }

  processFloorsBatch(projectId: UUID, access: RequestAccess = {}): Promise<Project> {
    return this.request<Project>(`/projects/${projectId}/floors/process-batch`, {
      method: "POST",
      headers: accessHeaders(access),
    });
  }

  uploadFloorplan(projectId: UUID, file: File, access: RequestAccess = {}): Promise<Project["active_upload"]> {
    const form = new FormData();
    form.append("file", file);
    return this.request<Project["active_upload"]>(`/projects/${projectId}/floorplan-uploads`, {
      method: "POST",
      body: form,
      headers: accessHeaders(access),
    });
  }

  startPlannerRun(
    projectId: UUID,
    floorplanUploadId: UUID,
    access: RequestAccess = {},
  ): Promise<PlannerRun> {
    return this.request<PlannerRun>(`/projects/${projectId}/planner-runs`, {
      method: "POST",
      json: { floorplan_upload_id: floorplanUploadId },
      headers: accessHeaders(access),
    });
  }

  createDrawnFloorplan(
    projectId: UUID,
    canvasPreset: CanvasPreset,
    access: RequestAccess = {},
  ): Promise<Project> {
    return this.request<Project>(`/projects/${projectId}/drawn-floorplan`, {
      method: "POST",
      json: { canvas_preset: canvasPreset },
      headers: accessHeaders(access),
    });
  }

  saveDrawnFloorplanGrid(
    projectId: UUID,
    struct: number[][],
    access: RequestAccess = {},
  ): Promise<DrawnFloorplanGridResponse> {
    return this.request<DrawnFloorplanGridResponse>(`/projects/${projectId}/drawn-floorplan/grid`, {
      method: "PUT",
      json: { struct },
      headers: accessHeaders(access),
    });
  }

  createDrawnFloorplanForFloor(
    projectId: UUID,
    floorId: UUID,
    canvasPreset: CanvasPreset,
    access: RequestAccess = {},
  ): Promise<Project["floors"][number]> {
    return this.request<Project["floors"][number]>(`/projects/${projectId}/floors/${floorId}/drawn-floorplan`, {
      method: "POST",
      json: { canvas_preset: canvasPreset },
      headers: accessHeaders(access),
    });
  }

  saveDrawnFloorplanGridForFloor(
    projectId: UUID,
    floorId: UUID,
    struct: number[][],
    access: RequestAccess = {},
  ): Promise<DrawnFloorplanGridResponse> {
    return this.request<DrawnFloorplanGridResponse>(
      `/projects/${projectId}/floors/${floorId}/drawn-floorplan/grid`,
      {
        method: "PUT",
        json: { struct },
        headers: accessHeaders(access),
      },
    );
  }

  getPlannerRun(plannerRunId: UUID, access: RequestAccess = {}): Promise<PlannerRun> {
    return this.request<PlannerRun>(`/planner-runs/${plannerRunId}`, {
      headers: accessHeaders(access),
    });
  }

  getReview(projectId: UUID, access: RequestAccess = {}, stage?: string): Promise<Review> {
    const query = stage ? `?stage=${encodeURIComponent(stage)}` : "";
    return this.request<Review>(`/projects/${projectId}/review${query}`, {
      headers: accessHeaders(access),
    });
  }

  saveReviewMarkers(
    projectId: UUID,
    body: {
      main_entry_json?: number[] | null;
      alarm_panel_location_json?: number[] | null;
      electric_board_json?: number[] | null;
      alarm_panel_criteria_json?: Record<string, unknown> | null;
      room_names_json?: Array<Record<string, unknown>> | null;
      current_step?: string | null;
      struct_patch_json?: Array<Record<string, number>>;
    },
    access: RequestAccess = {},
  ): Promise<Review> {
    const json: JsonBody = { ...body };
    if ("struct_patch_json" in body) json.struct_patch_json = body.struct_patch_json ?? [];
    return this.request<Review>(`/projects/${projectId}/review`, {
      method: "PATCH",
      json,
      headers: accessHeaders(access),
    });
  }

  approveReview(projectId: UUID, access: RequestAccess = {}): Promise<Review> {
    return this.request<Review>(`/projects/${projectId}/review/approve`, {
      method: "POST",
      headers: accessHeaders(access),
    });
  }

  getFloorReview(projectId: UUID, floorId: UUID, access: RequestAccess = {}, stage?: string): Promise<Review> {
    const query = stage ? `?stage=${encodeURIComponent(stage)}` : "";
    return this.request<Review>(`/projects/${projectId}/floors/${floorId}/review${query}`, {
      headers: accessHeaders(access),
    });
  }

  saveFloorReviewMarkers(
    projectId: UUID,
    floorId: UUID,
    body: {
      main_entry_json?: number[] | null;
      alarm_panel_location_json?: number[] | null;
      electric_board_json?: number[] | null;
      alarm_panel_criteria_json?: Record<string, unknown> | null;
      room_names_json?: Array<Record<string, unknown>> | null;
      current_step?: string | null;
      struct_patch_json?: Array<Record<string, number>>;
    },
    access: RequestAccess = {},
  ): Promise<Review> {
    const json: JsonBody = { ...body };
    if ("struct_patch_json" in body) json.struct_patch_json = body.struct_patch_json ?? [];
    return this.request<Review>(`/projects/${projectId}/floors/${floorId}/review`, {
      method: "PATCH",
      json,
      headers: accessHeaders(access),
    });
  }

  approveFloorReview(projectId: UUID, floorId: UUID, access: RequestAccess = {}): Promise<Review> {
    return this.request<Review>(`/projects/${projectId}/floors/${floorId}/review/approve`, {
      method: "POST",
      headers: accessHeaders(access),
    });
  }

  getFloorRisk(projectId: UUID, floorId: UUID, access: RequestAccess = {}): Promise<FloorRiskEntry> {
    return this.request<FloorRiskEntry>(`/projects/${projectId}/floors/${floorId}/risk`, {
      headers: accessHeaders(access),
    });
  }

  generateRisk(projectId: UUID, options: { regenerate?: boolean } = {}, access: RequestAccess = {}): Promise<Risk> {
    const query = options.regenerate ? "?regenerate=true" : "";
    return this.request<Risk>(`/projects/${projectId}/risk${query}`, {
      method: "POST",
      headers: accessHeaders(access),
    });
  }

  generateProposals(projectId: UUID, access: RequestAccess = {}): Promise<ProposalList> {
    return this.request<ProposalList>(`/projects/${projectId}/proposals`, {
      method: "POST",
      json: {},
      headers: accessHeaders(access),
    });
  }

  listProposals(projectId: UUID, access: RequestAccess = {}): Promise<ProposalList> {
    return this.request<ProposalList>(`/projects/${projectId}/proposals`, {
      headers: accessHeaders(access),
    });
  }

  selectProposal(
    projectId: UUID,
    proposalId: UUID,
    access: RequestAccess = {},
  ): Promise<{ selected_proposal_id: UUID }> {
    return this.request<{ selected_proposal_id: UUID }>(`/projects/${projectId}/proposal-selection`, {
      method: "POST",
      json: { proposal_id: proposalId },
      headers: accessHeaders(access),
    });
  }

  createKitPriceSnapshot(projectId: UUID, proposalId: UUID, access: RequestAccess = {}): Promise<KitPriceSnapshot> {
    return this.request<KitPriceSnapshot>(`/projects/${projectId}/kit-price-snapshots`, {
      method: "POST",
      json: { proposal_id: proposalId },
      headers: accessHeaders(access),
    });
  }

  createCheckoutSession(
    projectId: UUID,
    snapshotId: UUID,
    body: {
      customer: { full_name: string; email: string; phone?: string };
      property: {
        address_line1: string;
        address_line2?: string;
        city?: string;
        region?: string;
        postal_code?: string;
        country?: string;
      };
    },
    access: RequestAccess = {},
  ): Promise<CheckoutSession> {
    return this.request<CheckoutSession>("/checkout-sessions", {
      method: "POST",
      json: {
        project_id: projectId,
        kit_price_snapshot_id: snapshotId,
        ...body,
      },
      headers: accessHeaders(access),
    });
  }

  getCheckoutStatus(checkoutSessionId: UUID): Promise<CheckoutStatus> {
    return this.request<CheckoutStatus>(`/checkout-sessions/${checkoutSessionId}`);
  }

  getOrder(orderId: UUID): Promise<Order> {
    return this.request<Order>(`/orders/${orderId}`);
  }

  trackEvent(eventName: string, properties: JsonBody = {}): Promise<void> {
    return this.request<void>("/events", {
      method: "POST",
      json: { event_name: eventName, properties },
    }).catch(() => undefined);
  }

  listAdminOrders(adminToken: string): Promise<{ orders: AdminOrderSummary[] }> {
    return this.request<{ orders: AdminOrderSummary[] }>("/admin/orders", {
      headers: adminHeaders(adminToken),
    });
  }

  listAdminFulfillmentOrders(
    adminToken: string,
    filters: { fulfillment_status?: string } = {},
  ): Promise<{ orders: AdminFulfillmentOrder[] }> {
    const params = new URLSearchParams();
    if (filters.fulfillment_status) params.set("fulfillment_status", filters.fulfillment_status);
    const query = params.toString();
    return this.request<{ orders: AdminFulfillmentOrder[] }>(
      `/admin/fulfillment/orders${query ? `?${query}` : ""}`,
      {
        headers: adminHeaders(adminToken),
      },
    );
  }

  getAdminOrder(adminToken: string, orderId: UUID): Promise<AdminOrderDetail> {
    return this.request<AdminOrderDetail>(`/admin/orders/${orderId}`, {
      headers: adminHeaders(adminToken),
    });
  }

  getAdminOrderMatrix(adminToken: string, orderId: UUID): Promise<AdminOrderMatrix> {
    return this.request<AdminOrderMatrix>(`/admin/orders/${orderId}/matrix`, {
      headers: adminHeaders(adminToken),
    });
  }

  correctAdminOrderMatrix(
    adminToken: string,
    orderId: UUID,
    body: {
      pipeline: "detected" | "drawn";
      struct_patch_json?: Array<Record<string, number>>;
      struct?: number[][];
    },
  ): Promise<AdminOrderMatrixCorrectResponse> {
    return this.request<AdminOrderMatrixCorrectResponse>(`/admin/orders/${orderId}/matrix`, {
      method: "POST",
      headers: adminHeaders(adminToken),
      json: body,
    });
  }

  updateAdminFulfillment(
    adminToken: string,
    orderId: UUID,
    fulfillmentStatus: string,
  ): Promise<{ order_id: UUID; previous_fulfillment_status: string; fulfillment_status: string; audit_event_id: UUID }> {
    return this.request(`/admin/orders/${orderId}/fulfillment`, {
      method: "PATCH",
      headers: adminHeaders(adminToken),
      json: { fulfillment_status: fulfillmentStatus },
    });
  }

  resendAdminOrderConfirmation(adminToken: string, orderId: UUID): Promise<EmailAttempt> {
    return this.request<EmailAttempt>(`/admin/orders/${orderId}/emails/order-confirmation`, {
      method: "POST",
      headers: adminHeaders(adminToken),
    });
  }

  listAdminCatalog(adminToken: string, currency?: string): Promise<AdminCatalog> {
    const query = currency ? `?currency=${encodeURIComponent(currency)}` : "";
    return this.request<AdminCatalog>(`/admin/catalog${query}`, {
      headers: adminHeaders(adminToken),
    });
  }

  createAdminCatalogProduct(
    adminToken: string,
    body: {
      sku: string;
      device_type: string;
      name: string;
      description?: string;
      category: string;
      active?: boolean;
      currency?: string;
      unit_price_cents?: number;
    },
  ): Promise<AdminCatalogProduct> {
    return this.request<AdminCatalogProduct>("/admin/catalog/products", {
      method: "POST",
      headers: adminHeaders(adminToken),
      json: body,
    });
  }

  updateAdminCatalogProduct(
    adminToken: string,
    productId: UUID,
    body: Partial<Pick<AdminCatalogProduct, "sku" | "device_type" | "name" | "description" | "category" | "active">>,
  ): Promise<AdminCatalogProduct> {
    return this.request<AdminCatalogProduct>(`/admin/catalog/products/${productId}`, {
      method: "PATCH",
      headers: adminHeaders(adminToken),
      json: body,
    });
  }

  createAdminCatalogPrice(
    adminToken: string,
    productId: UUID,
    body: { currency: string; unit_price_cents: number },
  ): Promise<AdminCatalogProduct> {
    return this.request<AdminCatalogProduct>(`/admin/catalog/products/${productId}/prices`, {
      method: "POST",
      headers: adminHeaders(adminToken),
      json: body,
    });
  }

  listAdminProjects(
    adminToken: string,
    filters: { status?: string; entry_context?: string } = {},
  ): Promise<{ projects: AdminProjectSummary[] }> {
    const params = new URLSearchParams();
    if (filters.status) params.set("status", filters.status);
    if (filters.entry_context) params.set("entry_context", filters.entry_context);
    const query = params.toString();
    return this.request<{ projects: AdminProjectSummary[] }>(`/admin/projects${query ? `?${query}` : ""}`, {
      headers: adminHeaders(adminToken),
    });
  }

  getAdminProject(adminToken: string, projectId: UUID): Promise<AdminProjectDetail> {
    return this.request<AdminProjectDetail>(`/admin/projects/${projectId}`, {
      headers: adminHeaders(adminToken),
    });
  }

  createAdminAssistedProject(
    adminToken: string,
    body: {
      customer: { full_name: string; email: string; phone?: string };
      property: {
        address_line1: string;
        address_line2?: string;
        city?: string;
        region?: string;
        postal_code?: string;
        country?: string;
      };
      property_type?: string;
      occupancy_type?: string;
      objective?: string;
      city_area?: string;
    },
  ): Promise<AdminProjectDetail> {
    return this.request<AdminProjectDetail>("/admin/projects", {
      method: "POST",
      headers: adminHeaders(adminToken),
      json: body,
    });
  }

  createAdminCheckoutLink(
    adminToken: string,
    projectId: UUID,
    kitPriceSnapshotId?: UUID,
  ): Promise<{ checkout: CheckoutSession }> {
    return this.request<{ checkout: CheckoutSession }>(`/admin/projects/${projectId}/checkout-link`, {
      method: "POST",
      headers: adminHeaders(adminToken),
      json: { kit_price_snapshot_id: kitPriceSnapshotId ?? null },
    });
  }

  listSalesProjects(actor: SalesActor, filters: { status?: string } = {}): Promise<{ projects: AdminProjectSummary[] }> {
    const params = new URLSearchParams();
    if (filters.status) params.set("status", filters.status);
    const query = params.toString();
    return this.request<{ projects: AdminProjectSummary[] }>(`/sales/projects${query ? `?${query}` : ""}`, {
      headers: actorHeaders(actor),
    });
  }

  createSalesAssistedProject(actor: SalesActor, body: AssistedProjectCreateBody): Promise<AdminProjectDetail> {
    return this.request<AdminProjectDetail>("/sales/projects", {
      method: "POST",
      headers: actorHeaders(actor),
      json: body,
    });
  }

  createSalesCheckoutLink(
    actor: SalesActor,
    projectId: UUID,
    kitPriceSnapshotId?: UUID,
  ): Promise<SalesCheckoutLink> {
    return this.request<SalesCheckoutLink>(`/sales/projects/${projectId}/checkout-link`, {
      method: "POST",
      headers: actorHeaders(actor),
      json: { kit_price_snapshot_id: kitPriceSnapshotId ?? null },
    });
  }

  sendAssistantMessage(
    projectId: UUID,
    body: {
      messages: Array<{ role: "user" | "assistant"; content: string }>;
      step_id: string;
      lang: "es" | "en";
    },
    access: RequestAccess = {},
  ): Promise<{ answer: string; can_answer: boolean; used_fallback: boolean }> {
    return this.request(`/projects/${projectId}/assistant/messages`, {
      method: "POST",
      headers: accessHeaders(access),
      json: body,
    });
  }

  getAdminAssistantConfig(adminToken: string): Promise<AdminAssistantConfig> {
    return this.request<AdminAssistantConfig>("/admin/assistant", {
      headers: adminHeaders(adminToken),
    });
  }

  updateAdminAssistantPrompt(
    adminToken: string,
    body: AdminAssistantPromptUpdate,
  ): Promise<AdminAssistantPrompt> {
    return this.request<AdminAssistantPrompt>("/admin/assistant/prompt", {
      method: "PUT",
      headers: adminHeaders(adminToken),
      json: body,
    });
  }

  createAdminAssistantFaqEntry(
    adminToken: string,
    body: AdminAssistantFaqEntryCreate,
  ): Promise<AdminAssistantFaqEntry> {
    return this.request<AdminAssistantFaqEntry>("/admin/assistant/faq-entries", {
      method: "POST",
      headers: adminHeaders(adminToken),
      json: body,
    });
  }

  updateAdminAssistantFaqEntry(
    adminToken: string,
    entryId: UUID,
    body: AdminAssistantFaqEntryUpdate,
  ): Promise<AdminAssistantFaqEntry> {
    return this.request<AdminAssistantFaqEntry>(`/admin/assistant/faq-entries/${entryId}`, {
      method: "PATCH",
      headers: adminHeaders(adminToken),
      json: body,
    });
  }

  private async request<T>(
    path: string,
    options: {
      method?: string;
      json?: JsonBody;
      body?: BodyInit;
      headers?: HeadersInit;
    } = {},
  ): Promise<T> {
    const headers = new Headers(options.headers);
    if (options.json) headers.set("content-type", "application/json");
    const response = await this.fetcher(`${this.baseUrl}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.json ? JSON.stringify(options.json) : options.body,
    }).catch((error: unknown) => {
      if (error instanceof TypeError) {
        throw new ApiError(
          "No se pudo conectar con el servidor. Verificá que la API esté corriendo y reintentá.",
          0,
          error,
        );
      }
      throw error;
    });

    if (!response.ok) {
      const detail = await safeJson(response);
      const message =
        typeof detail === "object" && detail && "detail" in detail
          ? String((detail as { detail: unknown }).detail)
          : `API request failed with ${response.status}`;
      throw new ApiError(message, response.status, detail);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  }
}

function defaultFetch(): typeof fetch {
  if (typeof window !== "undefined") {
    return window.fetch.bind(window);
  }
  return globalThis.fetch.bind(globalThis);
}

function adminHeaders(adminToken: string): HeadersInit {
  return { "X-Admin-Token": adminToken };
}

function actorHeaders(actor: SalesActor | null | undefined): HeadersInit | undefined {
  if (!actor) return undefined;
  return {
    "X-Actor-Role": actor.role,
    "X-Actor-Email": actor.email,
  };
}

function accessHeaders(access: RequestAccess): HeadersInit | undefined {
  const headers = new Headers(actorHeaders(access.actor));
  let hasHeaders = Boolean(access.actor);
  if (access.entryContext) headers.set("X-Entry-Context", access.entryContext);
  hasHeaders ||= Boolean(access.entryContext);
  return hasHeaders ? headers : undefined;
}

async function safeJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

export type AdminAssistantPrompt = {
  prompt_id: UUID;
  version: number;
  system_prompt: string;
  fallback_idk_es: string;
  fallback_idk_en: string;
  fallback_no_price_es: string;
  fallback_no_price_en: string;
  fallback_out_of_scope_es: string;
  fallback_out_of_scope_en: string;
  is_active: boolean;
  created_by: string;
  created_at: string;
  updated_at: string;
};

export type AdminAssistantPromptUpdate = {
  system_prompt: string;
  fallback_idk_es: string;
  fallback_idk_en: string;
  fallback_no_price_es: string;
  fallback_no_price_en: string;
  fallback_out_of_scope_es: string;
  fallback_out_of_scope_en: string;
};

export type AdminAssistantFaqEntry = {
  entry_id: UUID;
  entry_key: string;
  step: string;
  scope: string;
  needs_project: string | null;
  q_es: string;
  q_en: string;
  a_es: string;
  a_en: string;
  enabled: boolean;
  sort_order: number;
  updated_by: string;
  created_at: string;
  updated_at: string;
};

export type AdminAssistantFaqEntryCreate = {
  entry_key: string;
  step: string;
  scope: string;
  needs_project?: string | null;
  q_es: string;
  q_en: string;
  a_es: string;
  a_en: string;
  enabled?: boolean;
  sort_order?: number;
};

export type AdminAssistantFaqEntryUpdate = Partial<AdminAssistantFaqEntryCreate> & {
  enabled?: boolean;
  sort_order?: number;
};

export type AdminAssistantConfig = {
  prompt: AdminAssistantPrompt;
  entries: AdminAssistantFaqEntry[];
};

export const api = new ApiClient();
