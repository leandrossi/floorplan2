import type {
  AdminCatalog,
  AdminCatalogProduct,
  AdminFulfillmentOrder,
  AdminOrderDetail,
  AdminOrderSummary,
  AdminProjectDetail,
  AdminProjectSummary,
  CheckoutSession,
  CheckoutStatus,
  EmailAttempt,
  KitPriceSnapshot,
  Order,
  Project,
  ProposalList,
  Review,
  Risk,
  UUID,
} from "./types";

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

  getProject(projectId: UUID): Promise<Project> {
    return this.request<Project>(`/projects/${projectId}`);
  }

  updateQualification(projectId: UUID, body: JsonBody): Promise<Project> {
    return this.request<Project>(`/projects/${projectId}/qualification`, {
      method: "PATCH",
      json: body,
    });
  }

  uploadFloorplan(projectId: UUID, file: File): Promise<Project["active_upload"]> {
    const form = new FormData();
    form.append("file", file);
    return this.request<Project["active_upload"]>(`/projects/${projectId}/floorplan-uploads`, {
      method: "POST",
      body: form,
    });
  }

  startPlannerRun(projectId: UUID, floorplanUploadId: UUID): Promise<Project["latest_planner_run"]> {
    return this.request<Project["latest_planner_run"]>(`/projects/${projectId}/planner-runs`, {
      method: "POST",
      json: { floorplan_upload_id: floorplanUploadId },
    });
  }

  getReview(projectId: UUID): Promise<Review> {
    return this.request<Review>(`/projects/${projectId}/review`);
  }

  saveReviewMarkers(
    projectId: UUID,
    body: {
      main_entry_json: number[] | null;
      electric_board_json: number[] | null;
      struct_patch_json?: Array<Record<string, number>>;
    },
  ): Promise<Review> {
    return this.request<Review>(`/projects/${projectId}/review`, {
      method: "PATCH",
      json: { ...body, struct_patch_json: body.struct_patch_json ?? [] },
    });
  }

  approveReview(projectId: UUID): Promise<Review> {
    return this.request<Review>(`/projects/${projectId}/review/approve`, {
      method: "POST",
    });
  }

  generateRisk(projectId: UUID, options: { regenerate?: boolean } = {}): Promise<Risk> {
    const query = options.regenerate ? "?regenerate=true" : "";
    return this.request<Risk>(`/projects/${projectId}/risk${query}`, {
      method: "POST",
    });
  }

  generateProposals(projectId: UUID): Promise<ProposalList> {
    return this.request<ProposalList>(`/projects/${projectId}/proposals`, {
      method: "POST",
      json: {},
    });
  }

  listProposals(projectId: UUID): Promise<ProposalList> {
    return this.request<ProposalList>(`/projects/${projectId}/proposals`);
  }

  selectProposal(projectId: UUID, proposalId: UUID): Promise<{ selected_proposal_id: UUID }> {
    return this.request<{ selected_proposal_id: UUID }>(`/projects/${projectId}/proposal-selection`, {
      method: "POST",
      json: { proposal_id: proposalId },
    });
  }

  createKitPriceSnapshot(projectId: UUID, proposalId: UUID): Promise<KitPriceSnapshot> {
    return this.request<KitPriceSnapshot>(`/projects/${projectId}/kit-price-snapshots`, {
      method: "POST",
      json: { proposal_id: proposalId },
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
  ): Promise<CheckoutSession> {
    return this.request<CheckoutSession>("/checkout-sessions", {
      method: "POST",
      json: {
        project_id: projectId,
        kit_price_snapshot_id: snapshotId,
        ...body,
      },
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

async function safeJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

export const api = new ApiClient();
