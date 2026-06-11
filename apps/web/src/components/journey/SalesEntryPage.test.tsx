import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { AdminProjectDetail, AdminProjectSummary } from "@/lib/types";
import { SalesEntryPage } from "./SalesEntryPage";

const salesApi = vi.hoisted(() => ({
  createSalesAssistedProject: vi.fn(),
  listSalesProjects: vi.fn(),
}));

const router = vi.hoisted(() => ({
  push: vi.fn(),
}));

vi.mock("@/lib/api", () => ({ api: salesApi }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

const assistedProject: AdminProjectSummary = {
  project_id: "assisted-1",
  status: "started",
  current_step: "upload",
  entry_context: "assisted_sales",
  selected_proposal_id: null,
  selected_security_level: null,
  created_at: "2026-06-08T00:00:00Z",
  updated_at: "2026-06-08T00:00:00Z",
  customer: {
    customer_id: "customer-1",
    full_name: "Ada Lovelace",
    email: "ada@example.test",
    phone: null,
    preferred_contact_channel: null,
    source: "assisted_sales",
  },
  property: null,
  latest_upload: null,
  latest_planner_run: null,
  proposal_count: 0,
  latest_checkout_session: null,
  order: null,
};

describe("SalesEntryPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
    salesApi.listSalesProjects.mockResolvedValue({ projects: [assistedProject] });
    salesApi.createSalesAssistedProject.mockResolvedValue({
      ...assistedProject,
      uploads: [],
      planner_runs: [],
      artifacts: [],
      review: null,
      proposals: [],
      checkout_sessions: [],
      email_attempts: [],
    } satisfies AdminProjectDetail);
  });

  it("saves seller role and email before loading assisted projects", async () => {
    render(<SalesEntryPage />);

    fireEvent.change(screen.getByLabelText("Seller email"), {
      target: { value: "seller@example.test" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save access" }));

    await waitFor(() =>
      expect(salesApi.listSalesProjects).toHaveBeenCalledWith({
        role: "sales",
        email: "seller@example.test",
      }),
    );
    expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
  });

  it("creates an assisted project and opens the seller plan route", async () => {
    window.localStorage.setItem(
      "floorplan_sales_actor",
      JSON.stringify({ role: "sales", email: "seller@example.test" }),
    );

    render(<SalesEntryPage />);

    fireEvent.change(screen.getByLabelText("Customer name"), { target: { value: "Ada Lovelace" } });
    fireEvent.change(screen.getByLabelText("Customer email"), { target: { value: "ada@example.test" } });
    fireEvent.change(screen.getByLabelText("Address"), { target: { value: "Rua Teste 123" } });
    fireEvent.click(screen.getByRole("button", { name: "Create and open wizard" }));

    await waitFor(() =>
      expect(salesApi.createSalesAssistedProject).toHaveBeenCalledWith(
        { role: "sales", email: "seller@example.test" },
        expect.objectContaining({
          customer: expect.objectContaining({ email: "ada@example.test", full_name: "Ada Lovelace" }),
          property: expect.objectContaining({ address_line1: "Rua Teste 123" }),
        }),
      ),
    );
    expect(router.push).toHaveBeenCalledWith("/vendedor-alarmas/plan/assisted-1");
  });
});
