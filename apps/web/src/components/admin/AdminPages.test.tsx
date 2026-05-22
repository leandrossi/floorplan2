import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AdminOrderDetailPage, AdminOrdersPage } from "./AdminPages";

const adminApi = vi.hoisted(() => ({
  listAdminOrders: vi.fn(),
  getAdminOrder: vi.fn(),
  updateAdminFulfillment: vi.fn(),
  resendAdminOrderConfirmation: vi.fn(),
}));

vi.mock("@/lib/api", () => ({ api: adminApi }));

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
  artifacts: [
    {
      artifact_id: "artifact-1",
      planner_run_id: "run-1",
      kind: "proposal_report",
      storage_uri: "local://proposal.json",
      mime_type: "application/json",
      metadata: null,
      created_at: "2026-05-22T12:00:00Z",
    },
  ],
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
    fireEvent.change(screen.getByLabelText("Status"), { target: { value: "scheduled" } });
    fireEvent.click(screen.getByText("Update status"));
    expect(await screen.findByText("Fulfillment updated from new to scheduled.")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Resend confirmation"));
    await waitFor(() => expect(adminApi.resendAdminOrderConfirmation).toHaveBeenCalledWith("dev-admin-token", "order-1"));
    expect(await screen.findByText("Created sent email attempt for ada@example.test.")).toBeInTheDocument();
  });
});
