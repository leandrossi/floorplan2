import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Project, Review } from "@/lib/types";
import { PlanJourney } from "./PlanJourney";

const journeyApi = vi.hoisted(() => ({
  getProject: vi.fn(),
  getReview: vi.fn(),
  startPlannerRun: vi.fn(),
  trackEvent: vi.fn(),
  uploadFloorplan: vi.fn(),
}));

vi.mock("@/lib/api", () => ({ api: journeyApi }));

vi.mock("./MatrixViewport", () => ({
  MatrixViewport: ({ ariaLabel }: { ariaLabel: string }) => <div role="img" aria-label={ariaLabel} />,
  deviceImageSrc: () => null,
}));

const baseProject: Project = {
  project_id: "project-1",
  status: "qualified",
  current_step: null,
  entry_context: "self_serve",
  selected_proposal_id: null,
  selected_security_level: null,
  qualification: {
    property_type: "house",
    occupancy_type: "main_residence",
    objective: "prevent_intrusion",
    city_area: "Lisbon",
  },
  active_upload: null,
  latest_planner_run: null,
  available_artifacts: [],
};

const uploadedProject: Project = {
  ...baseProject,
  status: "review",
  active_upload: {
    floorplan_upload_id: "upload-1",
    validation_status: "valid",
    original_filename: "floorplan.png",
    file_size_bytes: 12_345,
    preview_url: "/storage/uploads/floorplan-preview.png",
  },
  latest_planner_run: {
    planner_run_id: "run-1",
    status: "succeeded",
    phase: "review",
    progress: 1,
    error_code: null,
    error_message: null,
  },
  available_artifacts: [
    {
      artifact_id: "artifact-upload-preview",
      kind: "upload_preview",
      url: "/storage/uploads/floorplan-preview.png",
      mime_type: "image/png",
    },
    {
      artifact_id: "artifact-review-preview",
      kind: "review_preview",
      url: "/storage/review/review-preview.png",
      mime_type: "image/png",
    },
    {
      artifact_id: "artifact-review-bundle",
      kind: "review_bundle",
      url: "/storage/review/review-bundle.json",
      mime_type: "application/json",
    },
  ],
};

const reviewReady: Review = {
  review_id: "review-1",
  project_id: "project-1",
  planner_run_id: "run-1",
  status: "draft",
  main_entry_json: null,
  electric_board_json: null,
  struct_patch_json: [],
  validation: {
    blocking_errors: [],
    warnings: [],
    checklist: [],
    approval_allowed: false,
  },
  artifacts: {
    review_bundle_artifact_id: null,
    review_bundle_url: null,
    review_preview_url: null,
    approved_artifact_id: null,
    corrected_preview_url: null,
  },
  approved_at: null,
};

describe("PlanJourney upload flow", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      value: vi.fn(() => "blob:floorplan-preview"),
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      value: vi.fn(),
    });
  });

  it("shows a local preview when an image file is selected", async () => {
    journeyApi.getProject.mockResolvedValue(baseProject);

    render(<PlanJourney projectId="project-1" />);

    const input = await screen.findByLabelText("Floorplan file");
    expect(screen.getByText("Choose file")).toBeInTheDocument();
    expect(screen.getByText("No file selected")).toBeInTheDocument();

    const file = new File(["floorplan"], "floorplan.png", { type: "image/png" });
    fireEvent.change(input, { target: { files: [file] } });

    expect(screen.getByText("floorplan.png")).toBeInTheDocument();
    const preview = await screen.findByRole("img", { name: "Selected floorplan" });
    expect(preview).toHaveAttribute("src", "blob:floorplan-preview");
  });

  it("continues directly to plan validation after upload", async () => {
    journeyApi.getProject.mockResolvedValueOnce(baseProject).mockResolvedValueOnce(uploadedProject);
    journeyApi.getReview.mockResolvedValue(reviewReady);
    journeyApi.uploadFloorplan.mockResolvedValue(uploadedProject.active_upload);
    journeyApi.startPlannerRun.mockResolvedValue(uploadedProject.latest_planner_run);

    render(<PlanJourney projectId="project-1" />);

    const input = await screen.findByLabelText("Floorplan file");
    const file = new File(["floorplan"], "floorplan.png", { type: "image/png" });
    fireEvent.change(input, { target: { files: [file] } });
    fireEvent.click(screen.getByText("Upload and continue"));

    expect(await screen.findByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirm plan and continue" })).toBeInTheDocument();
    await waitFor(() => expect(journeyApi.startPlannerRun).toHaveBeenCalledWith("project-1", "upload-1"));
  });

  it("keeps future wizard steps disabled in the live shell", async () => {
    journeyApi.getProject.mockResolvedValue(baseProject);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("heading", { level: 1, name: "Upload the floorplan" })).toBeInTheDocument();
    expect(screen.getByTestId("wizard-nav-qualification")).toBeEnabled();
    expect(screen.getByTestId("wizard-nav-upload")).toBeEnabled();
    expect(screen.getByTestId("wizard-nav-plan-validation")).toBeDisabled();
  });

  it("shows an English continue CTA on plan validation", async () => {
    journeyApi.getProject.mockResolvedValue(uploadedProject);
    journeyApi.getReview.mockResolvedValue(reviewReady);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeInTheDocument();
    expect(screen.getByText("Does the detected plan match your home?")).toBeInTheDocument();

    const continueButton = screen.getByRole("button", { name: "Confirm plan and continue" });
    await waitFor(() => expect(continueButton).toBeEnabled());
  });
});
