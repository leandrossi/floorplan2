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

  it("sends the admin token for admin requests", async () => {
    const fetcher = vi.fn().mockResolvedValue(jsonResponse({ orders: [] }));
    const client = new ApiClient({ baseUrl: "http://api.test/api", fetcher });

    await client.listAdminOrders("secret-admin");

    const headers = fetcher.mock.calls[0][1].headers as Headers;
    expect(fetcher).toHaveBeenCalledWith("http://api.test/api/admin/orders", expect.any(Object));
    expect(headers.get("X-Admin-Token")).toBe("secret-admin");
  });
});
