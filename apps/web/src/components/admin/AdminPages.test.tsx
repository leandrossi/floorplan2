import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AdminCatalogPage, AdminFulfillmentPage, AdminOrderDetailPage, AdminOrdersPage, AdminProjectDetailPage } from "./AdminPages";

const { adminApi, ApiErrorMock } = vi.hoisted(() => {
  class ApiErrorMock extends Error {
    detail: unknown;
    constructor(message: string, detail?: unknown) {
      super(message);
      this.detail = detail;
    }
  }
  return {
    adminApi: {
      listAdminOrders: vi.fn(),
      listAdminFulfillmentOrders: vi.fn(),
      getAdminOrder: vi.fn(),
      getAdminProject: vi.fn(),
      updateAdminFulfillment: vi.fn(),
      resendAdminOrderConfirmation: vi.fn(),
      listAdminCatalog: vi.fn(),
      createAdminCatalogProduct: vi.fn(),
      updateAdminCatalogProduct: vi.fn(),
      createAdminCatalogPrice: vi.fn(),
      getAdminOrderMatrix: vi.fn(),
      correctAdminOrderMatrix: vi.fn(),
    },
    ApiErrorMock,
  };
});

vi.mock("@/lib/api", () => ({ api: adminApi, ApiError: ApiErrorMock }));
vi.mock("@/components/journey/MatrixViewport", () => ({
  MatrixViewport: () => <div data-testid="matrix-viewport" />,
  ROOM_PAINT_VALUE: -1,
}));

function setToken() {
  document.cookie = "floorplan_admin_token=dev-admin-token";
  localStorage.setItem("floorplan_admin_token", "dev-admin-token");
}

const orderSummary = {
  order_id: "order-1",
  order_number: "ORD-1",
  project_id: "project-1",
  payment_status: "paid",
  fulfillment_status: "new",
  selected_security_level: "recommended",
  total_cents: 34600,
  currency: "EUR",
  paid_at: "2026-05-22T12:00:00Z",
  customer: {
    customer_id: "customer-1",
    full_name: "Ada Lovelace",
    email: "ada@example.test",
    phone: "+351900000000",
    preferred_contact_channel: "email",
    source: "assisted_sales",
  },
  email_status: "failed",
  latest_email_error: "configured to fail",
};

const orderDetail = {
  ...orderSummary,
  checkout_session_id: "checkout-1",
  proposal_id: "proposal-1",
  kit_price_snapshot_id: "snapshot-1",
  payment_provider: "manual",
  payment_provider_reference: "pay_1",
  property: {
    property_id: "property-1",
    property_type: "house",
    occupancy_type: "main_residence",
    objective: "prevent_intrusion",
    city_area: "Lisbon",
    address_line1: "Rua Teste 123",
    address_line2: null,
    city: "Lisbon",
    region: null,
    postal_code: "1000-001",
    country: "PT",
  },
  line_items: [
    {
      sku: "panel",
      name: "Alarm panel",
      device_type: "panel",
      purpose: "Alarm control hub",
      quantity: 1,
      unit_price_cents: 19900,
      subtotal_cents: 19900,
    },
  ],
  paid_line_items: [
    {
      sku: "panel",
      name: "Alarm panel",
      device_type: "panel",
      purpose: "Alarm control hub",
      quantity: 1,
      unit_price_cents: 19900,
      subtotal_cents: 19900,
    },
  ],
  price_revision: {
    price_revision_status: "original",
    paid_total_cents: 34600,
    revised_total_cents: 34600,
    price_delta_cents: 0,
    currency: "EUR",
    line_items: [
      {
        sku: "panel",
        name: "Alarm panel",
        device_type: "panel",
        purpose: "Alarm control hub",
        quantity: 1,
        unit_price_cents: 19900,
        subtotal_cents: 19900,
      },
    ],
  },
  artifacts: [
    {
      artifact_id: "artifact-1",
      planner_run_id: "run-1",
      kind: "proposal_report",
      storage_uri: "local://proposal.json",
      url: "/api/artifacts/artifact-1/content?token=report",
      mime_type: "application/json",
      metadata: null,
      created_at: "2026-05-22T12:00:00Z",
    },
  ],
  floorplans: {
    source: "uploaded",
    original: {
      artifact_id: "artifact-original",
      label: "Original floorplan",
      kind: "upload",
      url: "/api/artifacts/artifact-original/content?token=original",
      mime_type: "image/png",
    },
    matrix_preview: {
      artifact_id: "artifact-matrix",
      label: "Generated matrix",
      kind: "review_preview",
      url: "/api/artifacts/artifact-matrix/content?token=matrix",
      mime_type: "image/png",
    },
    risk_overlay: {
      artifact_id: "artifact-risk",
      label: "Risk plan",
      kind: "risk_overlay",
      url: "/api/artifacts/artifact-risk/content?token=risk",
      mime_type: "image/png",
    },
    corrected: {
      artifact_id: "artifact-corrected",
      label: "Client-corrected floorplan",
      kind: "corrected_preview",
      url: "/api/artifacts/artifact-corrected/content?token=corrected",
      mime_type: "image/png",
    },
    final_with_devices: {
      artifact_id: "artifact-final",
      label: "Approved device plan",
      kind: "proposal_overlay",
      url: "/api/artifacts/artifact-final/content?token=final",
      mime_type: "image/png",
    },
  },
  email_attempts: [
    {
      email_id: "email-1",
      order_id: "order-1",
      kind: "order_confirmation",
      recipient_email: "ada@example.test",
      subject: "Order ORD-1 confirmed",
      provider: "logging",
      provider_message_id: null,
      status: "failed",
      error_message: "configured to fail",
      sent_at: null,
      created_at: "2026-05-22T12:00:00Z",
    },
  ],
};

const fulfillmentOrder = {
  ...orderSummary,
  checkout_session_id: "checkout-1",
  kit_price_snapshot_id: "snapshot-1",
  property: orderDetail.property,
  line_items: orderDetail.line_items,
};

const projectDetail = {
  project_id: "project-1",
  status: "priced",
  current_step: "checkout",
  entry_context: "self_serve",
  selected_proposal_id: null,
  selected_security_level: null,
  created_at: "2026-05-22T12:00:00Z",
  updated_at: "2026-05-22T12:00:00Z",
  customer: orderSummary.customer,
  property: orderDetail.property,
  latest_upload: null,
  latest_planner_run: null,
  proposal_count: 2,
  latest_checkout_session: null,
  order: null,
  uploads: [],
  planner_runs: [],
  artifacts: [],
  review: null,
  proposals: [
    {
      proposal_id: "proposal-1",
      planner_run_id: "run-1",
      review_id: "review-1",
      security_level: "basic",
      status: "ready",
      summary_text: null,
      device_counts: {},
      total_devices: 8,
      overlay_artifact_id: null,
      proposal_artifact_id: null,
      report_artifact_id: null,
      error_message: null,
      created_at: "2026-05-22T12:00:00Z",
    },
    {
      proposal_id: "proposal-2",
      planner_run_id: "run-1",
      review_id: "review-1",
      security_level: "basic",
      status: "ready",
      summary_text: null,
      device_counts: {},
      total_devices: 8,
      overlay_artifact_id: null,
      proposal_artifact_id: null,
      report_artifact_id: null,
      error_message: null,
      created_at: "2026-05-22T12:00:00Z",
    },
  ],
  checkout_sessions: [],
  email_attempts: [],
};

const catalogProduct = {
  product_id: "product-1",
  sku: "DEV-PANEL-001",
  device_type: "panel",
  name: "Alarm panel",
  description: null,
  category: "control",
  active: true,
  active_prices: [
    {
      price_catalog_item_id: "price-1",
      product_id: "product-1",
      currency: "EUR",
      unit_price_cents: 19900,
      effective_from: "2026-01-01T00:00:00Z",
      effective_to: null,
      active: true,
      created_at: "2026-05-22T12:00:00Z",
      updated_at: "2026-05-22T12:00:00Z",
    },
  ],
  latest_price: null,
  catalog_status: "ready",
  created_at: "2026-05-22T12:00:00Z",
  updated_at: "2026-05-22T12:00:00Z",
};

describe("admin pages", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    document.cookie = "floorplan_admin_token=; max-age=0";
    setToken();
  });

  it("renders paid orders from the admin API", async () => {
    adminApi.listAdminOrders.mockResolvedValue({ orders: [orderSummary] });

    render(<AdminOrdersPage />);

    expect(await screen.findByText("ORD-1")).toBeInTheDocument();
    expect(screen.getByText("ada@example.test")).toBeInTheDocument();
    expect(screen.getByText("recommended")).toBeInTheDocument();
    expect(adminApi.listAdminOrders).toHaveBeenCalledWith("dev-admin-token");
  });

  it("updates fulfillment and resends failed confirmations", async () => {
    adminApi.getAdminOrder.mockResolvedValue(orderDetail);
    adminApi.updateAdminFulfillment.mockResolvedValue({
      order_id: "order-1",
      previous_fulfillment_status: "new",
      fulfillment_status: "scheduled",
      audit_event_id: "event-1",
    });
    adminApi.resendAdminOrderConfirmation.mockResolvedValue({
      ...orderDetail.email_attempts[0],
      email_id: "email-2",
      status: "sent",
      error_message: null,
      provider_message_id: "msg-2",
    });

    render(<AdminOrderDetailPage orderId="order-1" />);

    expect(await screen.findByText("configured to fail")).toBeInTheDocument();
    expect(screen.getByText("Uploaded plan").closest("a")).toHaveAttribute(
      "href",
      "http://localhost:8000/api/artifacts/artifact-original/content?token=original",
    );
    expect(screen.getByText("Plan with devices").closest("a")).toHaveAttribute("target", "_blank");
    fireEvent.change(screen.getByLabelText("Status"), { target: { value: "scheduled" } });
    fireEvent.click(screen.getByText("Update status"));
    expect(await screen.findByText("Fulfillment updated from new to scheduled.")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Resend confirmation"));
    await waitFor(() => expect(adminApi.resendAdminOrderConfirmation).toHaveBeenCalledWith("dev-admin-token", "order-1"));
    expect(await screen.findByText("Created sent email attempt for ada@example.test.")).toBeInTheDocument();
  });

  it("renders fulfillment orders with customer and kit items", async () => {
    adminApi.listAdminFulfillmentOrders.mockResolvedValue({ orders: [fulfillmentOrder] });

    render(<AdminFulfillmentPage />);

    expect(await screen.findByText("ORD-1")).toBeInTheDocument();
    expect(screen.getByText("Rua Teste 123")).toBeInTheDocument();
    expect(screen.getByText("Alarm panel")).toBeInTheDocument();
    expect(screen.getByText("x 1")).toBeInTheDocument();
    expect(adminApi.listAdminFulfillmentOrders).toHaveBeenCalledWith("dev-admin-token", {
      fulfillment_status: undefined,
    });
  });

  it("renders duplicate project timeline labels without duplicate React keys", async () => {
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
    adminApi.getAdminProject.mockResolvedValue(projectDetail);

    try {
      render(<AdminProjectDetailPage projectId="project-1" />);

      expect(await screen.findAllByText("basic · ready · 8 devices")).toHaveLength(2);
      expect(consoleError.mock.calls.some((args) => args.join(" ").includes("Encountered two children with the same key"))).toBe(false);
      expect(adminApi.getAdminProject).toHaveBeenCalledWith("dev-admin-token", "project-1");
    } finally {
      consoleError.mockRestore();
    }
  });

  it("renders catalog and creates new prices", async () => {
    adminApi.listAdminCatalog.mockResolvedValue({ products: [catalogProduct], issues: [] });
    adminApi.createAdminCatalogPrice.mockResolvedValue({
      ...catalogProduct,
      active_prices: [{ ...catalogProduct.active_prices[0], unit_price_cents: 3000 }],
    });

    render(<AdminCatalogPage />);

    expect(await screen.findByText("Alarm panel")).toBeInTheDocument();
    expect(screen.getByText("\u20ac199,00")).toBeInTheDocument();
    const priceInput = screen.getByLabelText("New price for DEV-PANEL-001");
    expect(priceInput).toHaveAttribute("placeholder", "\u20ac30,00");
    fireEvent.change(priceInput, { target: { value: "3000" } });
    expect(priceInput).toHaveValue("\u20ac30,00");
    fireEvent.click(screen.getByText("Save price"));

    await waitFor(() =>
      expect(adminApi.createAdminCatalogPrice).toHaveBeenCalledWith("dev-admin-token", "product-1", {
        currency: "EUR",
        unit_price_cents: 3000,
      }),
    );
    expect(await screen.findByText("Price updated. Existing orders and price snapshots were not changed.")).toBeInTheDocument();
  });

  it("renders recalculated price revision details after a correction", async () => {
    adminApi.getAdminOrder.mockResolvedValue({
      ...orderDetail,
      price_revision: {
        ...orderDetail.price_revision,
        price_revision_status: "price_adjusted",
        revised_total_cents: 36100,
        price_delta_cents: 1500,
      },
    });

    render(<AdminOrderDetailPage orderId="order-1" />);

    expect(await screen.findByText("\u20ac361,00")).toBeInTheDocument();
    expect(screen.getByText("\u20ac15,00")).toBeInTheDocument();
    expect(
      screen.getByText("Kit price was recalculated after a matrix correction. Reconcile payment offline."),
    ).toBeInTheDocument();
  });

  it("opens the matrix editor and saves a correction", async () => {
    adminApi.getAdminOrder.mockResolvedValue(orderDetail);
    adminApi.getAdminOrderMatrix.mockResolvedValue({
      order_id: "order-1",
      pipeline: "detected",
      can_edit: true,
      edit_blocked_reason: null,
      struct: [
        [1, 1],
        [1, 4],
      ],
      rooms: null,
      rooms_inferred: null,
      grid_shape: [2, 2],
      struct_patch_json: [],
      main_entry_json: [0, 0],
      alarm_panel_location_json: [1, 1],
      validation: null,
      matrix_preview_url: null,
      planner_run_id: "run-1",
    });
    adminApi.correctAdminOrderMatrix.mockResolvedValue({
      floorplans: orderDetail.floorplans,
      price: {
        ...orderDetail.price_revision,
        price_revision_status: "price_adjusted",
        revised_total_cents: 36100,
        price_delta_cents: 1500,
      },
    });

    render(<AdminOrderDetailPage orderId="order-1" />);

    fireEvent.click(await screen.findByText("Correct matrix"));

    expect(await screen.findByTestId("matrix-viewport")).toBeInTheDocument();
    await waitFor(() => expect(adminApi.getAdminOrderMatrix).toHaveBeenCalledWith("dev-admin-token", "order-1"));

    const saveButton = screen.getByText("Save and recalculate");
    await waitFor(() => expect(saveButton).not.toBeDisabled());
    fireEvent.click(saveButton);

    await waitFor(() =>
      expect(adminApi.correctAdminOrderMatrix).toHaveBeenCalledWith(
        "dev-admin-token",
        "order-1",
        expect.objectContaining({ pipeline: "detected", struct_patch_json: [] }),
      ),
    );
    await waitFor(() => expect(screen.queryByTestId("matrix-viewport")).not.toBeInTheDocument());
  });
});
