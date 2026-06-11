import { describe, expect, it, vi } from "vitest";
import { ApiClient } from "./api";

function jsonResponse(body: unknown, init: ResponseInit = {}) {
  return new Response(JSON.stringify(body), {
    status: init.status ?? 200,
    headers: { "content-type": "application/json" },
  });
}

describe("ApiClient", () => {
  it("creates projects through the backend API", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      jsonResponse({
        project_id: "project-1",
        status: "started",
        current_step: null,
        entry_context: "self_serve",
        selected_proposal_id: null,
        selected_security_level: null,
        qualification: null,
        active_upload: null,
        latest_planner_run: null,
        available_artifacts: [],
      }),
    );
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    const project = await client.createProject();

    expect(project.project_id).toBe("project-1");
    expect(fetcher).toHaveBeenCalledWith(
      "http://api.test/api/projects",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ entry_context: "self_serve" }),
      }),
    );
  });

  it("does not send frontend amount or currency when creating checkout", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      jsonResponse({
        checkout_session_id: "checkout-1",
        project_id: "project-1",
        kit_price_snapshot_id: "snapshot-1",
        provider: "manual",
        provider_session_id: "manual_checkout-1",
        checkout_url: "manual://checkout/manual_checkout-1",
        status: "created",
        amount_cents: 34600,
        currency: "EUR",
        expires_at: "2026-05-23T00:00:00Z",
      }),
    );
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.createCheckoutSession("project-1", "snapshot-1", {
      customer: { full_name: "Ada", email: "ada@example.test" },
      property: { address_line1: "Rua Teste 123" },
    });

    const body = JSON.parse(fetcher.mock.calls[0][1].body as string);
    expect(body).toMatchObject({
      project_id: "project-1",
      kit_price_snapshot_id: "snapshot-1",
    });
    expect(body.amount_cents).toBeUndefined();
    expect(body.currency).toBeUndefined();
  });

  it("throws ApiError with backend detail", async () => {
    const fetcher = vi.fn().mockResolvedValue(jsonResponse({ detail: "Price snapshot expired." }, { status: 409 }));
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await expect(client.getProject("missing")).rejects.toMatchObject({
      status: 409,
      message: "Price snapshot expired.",
    });
  });

  it("does not block when event tracking fails", async () => {
    const fetcher = vi.fn().mockResolvedValue(jsonResponse({ detail: "nope" }, { status: 500 }));
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await expect(client.trackEvent("web_test")).resolves.toBeUndefined();
  });

  it("can request regenerated risk overlays", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      jsonResponse({
        status: "ready",
        review_id: "review-1",
        artifact_id: "artifact-1",
        summary_text: "Ready.",
        risk_overlay_url: "/storage/risk.png",
        legend: [],
        details: [],
      }),
    );
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.generateRisk("project-1", { regenerate: true });

    expect(fetcher).toHaveBeenCalledWith(
      "http://api.test/api/projects/project-1/risk?regenerate=true",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("polls planner runs with entry context and seller actor when provided", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      jsonResponse({
        planner_run_id: "run-1",
        project_id: "project-1",
        status: "processing",
        phase: "rasterizing",
        progress: 0.4,
        error_code: null,
        error_message: null,
        started_at: "2026-06-09T00:00:00Z",
        finished_at: null,
        artifacts: [],
      }),
    );
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.getPlannerRun("run-1", {
      actor: { role: "sales", email: "seller@example.test" },
      entryContext: "assisted_sales",
    });

    const headers = fetcher.mock.calls[0][1].headers as Headers;
    expect(fetcher).toHaveBeenCalledWith("http://api.test/api/planner-runs/run-1", expect.any(Object));
    expect(headers.get("X-Actor-Role")).toBe("sales");
    expect(headers.get("X-Actor-Email")).toBe("seller@example.test");
    expect(headers.get("X-Entry-Context")).toBe("assisted_sales");
  });

  it("sends self-serve entry context for customer wizard requests", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      jsonResponse({
        project_id: "project-1",
        status: "started",
        current_step: null,
        entry_context: "self_serve",
        selected_proposal_id: null,
        selected_security_level: null,
        qualification: null,
        active_upload: null,
        latest_planner_run: null,
        available_artifacts: [],
      }),
    );
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.getProject("project-1", { entryContext: "self_serve" });

    const headers = fetcher.mock.calls[0][1].headers as Headers;
    expect(headers.get("X-Entry-Context")).toBe("self_serve");
  });

  it("sends assisted-sales entry context and seller actor for seller wizard requests", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      jsonResponse({
        project_id: "project-1",
        status: "qualified",
        current_step: "upload",
        entry_context: "assisted_sales",
        selected_proposal_id: null,
        selected_security_level: null,
        qualification: null,
        active_upload: null,
        latest_planner_run: null,
        available_artifacts: [],
      }),
    );
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.updateQualification(
      "project-1",
      { property_type: "house" },
      { actor: { role: "sales", email: "seller@example.test" }, entryContext: "assisted_sales" },
    );

    const headers = fetcher.mock.calls[0][1].headers as Headers;
    expect(headers.get("X-Actor-Role")).toBe("sales");
    expect(headers.get("X-Actor-Email")).toBe("seller@example.test");
    expect(headers.get("X-Entry-Context")).toBe("assisted_sales");
  });

  it("can save review alarm panel fields without legacy marker fields", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      jsonResponse({
        review_id: "review-1",
        project_id: "project-1",
        planner_run_id: "run-1",
        status: "draft",
        main_entry_json: null,
        alarm_panel_location_json: [3, 4],
        electric_board_json: [3, 4],
        alarm_panel_criteria_json: { electric_availability_confirmed: true },
        room_candidates: [],
        room_names_json: [],
        struct_patch_json: [],
        validation: {
          blocking_errors: [],
          warnings: [],
          checklist: [],
          approval_allowed: true,
        },
        artifacts: {
          review_bundle_artifact_id: null,
          review_bundle_url: null,
          review_preview_url: null,
          approved_artifact_id: null,
          corrected_preview_url: null,
        },
        approved_at: null,
      }),
    );
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.saveReviewMarkers("project-1", {
      alarm_panel_location_json: [3, 4],
      alarm_panel_criteria_json: { electric_availability_confirmed: true },
      room_names_json: [],
    });

    expect(JSON.parse(fetcher.mock.calls[0][1].body as string)).toEqual({
      alarm_panel_location_json: [3, 4],
      alarm_panel_criteria_json: { electric_availability_confirmed: true },
      room_names_json: [],
    });
  });

  it("sends the admin token for admin requests", async () => {
    const fetcher = vi.fn().mockResolvedValue(jsonResponse({ orders: [] }));
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.listAdminOrders("secret-admin");

    const headers = fetcher.mock.calls[0][1].headers as Headers;
    expect(fetcher).toHaveBeenCalledWith("http://api.test/api/admin/orders", expect.any(Object));
    expect(headers.get("X-Admin-Token")).toBe("secret-admin");
  });

  it("sends seller role and email for sales project requests", async () => {
    const fetcher = vi.fn().mockResolvedValue(jsonResponse({ projects: [] }));
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.listSalesProjects({ role: "sales", email: "seller@example.test" });

    const headers = fetcher.mock.calls[0][1].headers as Headers;
    expect(fetcher).toHaveBeenCalledWith("http://api.test/api/sales/projects", expect.any(Object));
    expect(headers.get("X-Actor-Role")).toBe("sales");
    expect(headers.get("X-Actor-Email")).toBe("seller@example.test");
  });

  it("creates sales checkout links through the sales endpoint", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      jsonResponse({
        checkout: {
          checkout_session_id: "checkout-1",
          project_id: "project-1",
          kit_price_snapshot_id: "snapshot-1",
          provider: "manual",
          provider_session_id: "manual_checkout-1",
          checkout_url: "manual://checkout/manual_checkout-1",
          status: "created",
          amount_cents: 12000,
          currency: "EUR",
          expires_at: "2026-06-09T00:00:00Z",
        },
        delivery: { mode: "link_only", email_status: "not_sent" },
      }),
    );
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.createSalesCheckoutLink({ role: "sales", email: "seller@example.test" }, "project-1", "snapshot-1");

    const headers = fetcher.mock.calls[0][1].headers as Headers;
    expect(fetcher).toHaveBeenCalledWith(
      "http://api.test/api/sales/projects/project-1/checkout-link",
      expect.any(Object),
    );
    expect(headers.get("X-Actor-Role")).toBe("sales");
    expect(headers.get("X-Actor-Email")).toBe("seller@example.test");
    expect(JSON.parse(fetcher.mock.calls[0][1].body as string)).toEqual({
      kit_price_snapshot_id: "snapshot-1",
    });
  });

  it("creates catalog prices through protected admin endpoints", async () => {
    const fetcher = vi.fn().mockResolvedValue(jsonResponse({ product_id: "product-1" }));
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.createAdminCatalogPrice("secret-admin", "product-1", {
      currency: "EUR",
      unit_price_cents: 20900,
    });

    const headers = fetcher.mock.calls[0][1].headers as Headers;
    expect(fetcher).toHaveBeenCalledWith("http://api.test/api/admin/catalog/products/product-1/prices", expect.any(Object));
    expect(headers.get("X-Admin-Token")).toBe("secret-admin");
    expect(JSON.parse(fetcher.mock.calls[0][1].body as string)).toEqual({
      currency: "EUR",
      unit_price_cents: 20900,
    });
  });
});
