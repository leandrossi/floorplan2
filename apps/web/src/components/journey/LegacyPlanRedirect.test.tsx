import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";
import type { Project } from "@/lib/types";
import { LegacyPlanRedirect } from "./LegacyPlanRedirect";

const redirectApi = vi.hoisted(() => ({
  getProject: vi.fn(),
}));

const router = vi.hoisted(() => ({
  replace: vi.fn(),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: redirectApi };
});
vi.mock("next/navigation", () => ({ useRouter: () => router }));

const baseProject: Project = {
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
  floor_count: 1,
  global_source_type: null,
  main_floor_index: 0,
  floors: [],
  active_floor_id: null,
};

describe("LegacyPlanRedirect", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
  });

  it("redirects legacy self-serve plans to the customer route", async () => {
    redirectApi.getProject.mockResolvedValue(baseProject);

    render(<LegacyPlanRedirect projectId="project-1" />);

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/cliente-final/plan/project-1"));
  });

  it("redirects legacy assisted plans to the seller route", async () => {
    window.localStorage.setItem(
      "floorplan_sales_actor",
      JSON.stringify({ role: "sales", email: "seller@example.test" }),
    );
    redirectApi.getProject.mockResolvedValue({ ...baseProject, entry_context: "assisted_sales" });

    render(<LegacyPlanRedirect projectId="project-1" />);

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/vendedor-alarmas/plan/project-1"));
    expect(redirectApi.getProject).toHaveBeenCalledWith("project-1", {
      actor: { role: "sales", email: "seller@example.test" },
    });
  });

  it("falls forward to the seller route when public project context is forbidden", async () => {
    redirectApi.getProject.mockRejectedValue(new ApiError("Forbidden", 403, null));

    render(<LegacyPlanRedirect projectId="project-1" />);

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/vendedor-alarmas/plan/project-1"));
  });
});
