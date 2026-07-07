import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Project } from "@/lib/types";
import { LandingPage } from "./LandingPage";

const landingApi = vi.hoisted(() => ({
  createProject: vi.fn(),
  trackEvent: vi.fn(),
}));

const router = vi.hoisted(() => ({
  push: vi.fn(),
}));

vi.mock("@/lib/api", () => ({ api: landingApi }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

const project: Project = {
  project_id: "project-1",
  status: "qualified",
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

describe("LandingPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    landingApi.createProject.mockResolvedValue(project);
    landingApi.trackEvent.mockResolvedValue(undefined);
  });

  it("renders the Officina-style entry page", () => {
    const { container } = render(<LandingPage />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Turn a floorplan into a clear alarm kit." }),
    ).toBeInTheDocument();
    expect(container.querySelector('img[src="/cover-01-blueprint-ai.png"]')).toBeInTheDocument();
    expect(screen.getByText("No guesswork")).toBeInTheDocument();
    expect(screen.getByText("Pay only after the final kit and price are confirmed.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Start my plan" })).toBeEnabled();
  });

  it("starts a project from the primary CTA", async () => {
    render(<LandingPage />);

    fireEvent.click(screen.getByRole("button", { name: "Start my plan" }));

    await waitFor(() => expect(landingApi.createProject).toHaveBeenCalledTimes(1));
    expect(landingApi.trackEvent).toHaveBeenCalledWith("web_landing_cta_clicked", { project_id: "project-1" });
    expect(router.push).toHaveBeenCalledWith("/cliente-final/plan/project-1");
  });
});
