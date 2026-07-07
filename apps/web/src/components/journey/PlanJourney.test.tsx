import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";
import type { Project, Review } from "@/lib/types";
import { PlanJourney } from "./PlanJourney";

const journeyApi = vi.hoisted(() => ({
  createCheckoutSession: vi.fn(),
  createKitPriceSnapshot: vi.fn(),
  createSalesCheckoutLink: vi.fn(),
  getPlannerRun: vi.fn(),
  getProject: vi.fn(),
  getReview: vi.fn(),
  getFloorReview: vi.fn(),
  saveFloorReviewMarkers: vi.fn(),
  listProposals: vi.fn(),
  saveReviewMarkers: vi.fn(),
  startPlannerRun: vi.fn(),
  trackEvent: vi.fn(),
  uploadFloorplan: vi.fn(),
  uploadFloorplanForFloor: vi.fn(),
  setupFloors: vi.fn(),
  setGlobalFloorSource: vi.fn(),
}));

const router = vi.hoisted(() => ({
  replace: vi.fn(),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: journeyApi };
});
vi.mock("next/navigation", () => ({ useRouter: () => router }));

vi.mock("./MatrixViewport", () => ({
  MatrixViewport: ({
    ariaLabel,
    highlightedRoom,
  }: {
    ariaLabel: string;
    highlightedRoom?: { source: string; rawId: number } | null;
  }) => (
    <div
      role="img"
      aria-label={ariaLabel}
      data-highlighted-room={highlightedRoom ? `${highlightedRoom.source}:${highlightedRoom.rawId}` : ""}
    />
  ),
  deviceImageSrc: () => null,
  ROOM_PAINT_VALUE: -1,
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
  floor_count: 1,
  global_source_type: "upload",
  main_floor_index: 0,
  floors: [
    {
      floor_id: "floor-0",
      floor_index: 0,
      label: "Planta baja",
      source_type: "upload",
      status: "pending_source",
      is_main_floor: true,
      template_id: null,
      active_upload: null,
      latest_planner_run: null,
      review_id: null,
    },
  ],
  active_floor_id: "floor-0",
  active_upload: null,
  latest_planner_run: null,
  available_artifacts: [],
};

const uploadedProject: Project = {
  ...baseProject,
  status: "review",
  global_source_type: null,
  floors: [],
  active_floor_id: null,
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
    pipeline_version: "mvp",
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

const processingProject: Project = {
  ...uploadedProject,
  status: "processing",
  current_step: "processing",
  latest_planner_run: {
    planner_run_id: "run-1",
    status: "processing",
    phase: "rasterizing",
    progress: 0.4,
    pipeline_version: "mvp",
    error_code: null,
    error_message: null,
  },
  available_artifacts: [uploadedProject.available_artifacts[0]],
};

const reviewReady: Review = {
  review_id: "review-1",
  project_id: "project-1",
  planner_run_id: "run-1",
  floorplan_source: "detected",
  status: "draft",
  main_entry_json: null,
  alarm_panel_location_json: null,
  electric_board_json: null,
  alarm_panel_criteria_json: null,
  room_candidates: [],
  room_names_json: null,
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

const reviewMissingRoomNames: Review = {
  ...reviewReady,
  room_candidates: [
    {
      room_key: "room_1",
      source: "detected",
      raw_id: 1,
      required: true,
      name: null,
    },
  ],
  validation: {
    blocking_errors: ["Room name is required for room_1."],
    warnings: [],
    checklist: [
      {
        id: "room_names_required",
        label: "Required room names",
        ok: false,
        blocks_proposal: true,
        detail: "1 room name(s) missing.",
      },
    ],
    field_errors: {
      "room_names_json.room_1.name": ["Room name is required."],
    },
    approval_allowed: false,
  },
};

const reviewPlanCheckRoomNameBlockers: Review = {
  ...reviewMissingRoomNames,
  validation: {
    ...reviewMissingRoomNames.validation,
    blocking_errors: [
      "No room names",
      "Planta baja still needs required room names before continuing.",
      "Room name is required for room_1.",
    ],
    checklist: [
      ...reviewMissingRoomNames.validation.checklist,
      {
        id: "room_names_project_unique",
        label: "Unique room names across floors",
        ok: true,
        blocks_proposal: true,
      },
    ],
  },
};

const reviewTwoMissingRoomNames: Review = {
  ...reviewReady,
  room_candidates: [
    {
      room_key: "room_1",
      source: "detected",
      raw_id: 1,
      required: true,
      name: null,
    },
    {
      room_key: "room_2",
      source: "detected",
      raw_id: 2,
      required: true,
      name: null,
    },
  ],
  validation: {
    blocking_errors: ["Room name is required for room_1.", "Room name is required for room_2."],
    warnings: [],
    checklist: [
      {
        id: "room_names_required",
        label: "Required room names",
        ok: false,
        blocks_proposal: true,
        detail: "2 room name(s) missing.",
      },
    ],
    field_errors: {
      "room_names_json.room_1.name": ["Room name is required."],
      "room_names_json.room_2.name": ["Room name is required."],
    },
    approval_allowed: false,
  },
};

function roomNamingReviewForFloor(floorId: string, names: Array<string | null>): Review {
  const candidates = reviewTwoMissingRoomNames.room_candidates.map((candidate, index) => ({
    ...candidate,
    name: names[index] ?? null,
  }));
  return {
    ...reviewTwoMissingRoomNames,
    review_id: `review-${floorId}`,
    floor_id: floorId,
    room_candidates: candidates,
    room_names_json: candidates.map((candidate) => ({
      room_key: candidate.room_key,
      source: candidate.source,
      raw_id: candidate.raw_id,
      name: candidate.name ?? "",
    })),
    validation: {
      blocking_errors: [],
      warnings: [],
      checklist: [],
      field_errors: {},
      approval_allowed: false,
    },
  };
}

const roomNamingProject: Project = {
  ...uploadedProject,
  current_step: "room-naming",
};

const multifloorRoomNamingProject: Project = {
  ...uploadedProject,
  floor_count: 2,
  global_source_type: "template",
  main_floor_index: 0,
  active_floor_id: "floor-0",
  current_step: "room-naming",
  floors: [
    {
      floor_id: "floor-0",
      floor_index: 0,
      label: "Planta baja",
      source_type: "template",
      status: "ready_for_review",
      is_main_floor: true,
      template_id: "res-2bed-1bath-001",
      active_upload: null,
      latest_planner_run: {
        planner_run_id: "run-floor-0",
        status: "succeeded",
        phase: "review",
        progress: 1,
        pipeline_version: "template",
        error_code: null,
        error_message: null,
      },
      review_id: "review-floor-0",
    },
    {
      floor_id: "floor-1",
      floor_index: 1,
      label: "Planta 1",
      source_type: "template",
      status: "ready_for_review",
      is_main_floor: false,
      template_id: "res-2bed-1bath-001",
      active_upload: null,
      latest_planner_run: {
        planner_run_id: "run-floor-1",
        status: "succeeded",
        phase: "review",
        progress: 1,
        pipeline_version: "template",
        error_code: null,
        error_message: null,
      },
      review_id: "review-floor-1",
    },
  ],
};

const assistedProposalProject: Project = {
  ...uploadedProject,
  status: "proposal_ready",
  current_step: "proposals",
  entry_context: "assisted_sales",
  selected_proposal_id: "proposal-1",
  selected_security_level: "recommended",
};

const recommendedProposal = {
  proposal_id: "proposal-1",
  security_level: "recommended",
  label: "Recommended",
  status: "ready",
  summary_text: "Ready",
  positioning_text: "Balanced",
  simple_explanation: "Balanced",
  device_counts: { panel: 1 },
  devices: [{ id: "panel-1", device_type: "panel", label: "Panel Hall", cell: [1, 1] }],
  total_devices: 1,
  grid_h: 3,
  grid_w: 3,
  overlay_url: null,
  is_recommended: true,
  is_selected: true,
};

const kitPriceSnapshot = {
  kit_price_snapshot_id: "snapshot-1",
  project_id: "project-1",
  proposal_id: "proposal-1",
  status: "draft",
  selected_security_level: "recommended",
  package_label: "Recommended",
  line_items: [
    {
      sku: "PANEL-1",
      name: "Alarm panel",
      device_type: "panel",
      purpose: "control",
      quantity: 1,
      unit_price_cents: 12000,
      subtotal_cents: 12000,
    },
  ],
  subtotal_cents: 12000,
  tax_cents: 0,
  discount_cents: 0,
  total_cents: 12000,
  currency: "EUR",
  expires_at: "2026-06-09T00:00:00Z",
  checkout_available: true,
  blocking_reason: null,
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
    window.localStorage.clear();
  });

  it("redirects the seller wizard away from self-serve projects", async () => {
    window.localStorage.setItem(
      "floorplan_sales_actor",
      JSON.stringify({ role: "sales", email: "seller@example.test" }),
    );
    journeyApi.getProject.mockResolvedValue(baseProject);

    render(<PlanJourney expectedEntryContext="assisted_sales" projectId="project-1" />);

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/cliente-final/plan/project-1"));
    expect(journeyApi.getProject).toHaveBeenCalledWith("project-1", {
      actor: { role: "sales", email: "seller@example.test" },
      entryContext: "assisted_sales",
    });
  });

  it("redirects the customer wizard when an assisted project is rejected by context", async () => {
    journeyApi.getProject.mockRejectedValue(new ApiError("Forbidden", 403, null));

    render(<PlanJourney expectedEntryContext="self_serve" projectId="project-1" />);

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/vendedor-alarmas/plan/project-1"));
    expect(journeyApi.getProject).toHaveBeenCalledWith("project-1", {
      actor: null,
      entryContext: "self_serve",
    });
  });

  it("shows the single-floor upload form", async () => {
    journeyApi.getProject.mockResolvedValue(baseProject);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByLabelText("File for Planta baja")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save Planta baja file" })).toBeInTheDocument();
  });

  it("continues directly to plan validation after upload", async () => {
    journeyApi.getProject
      .mockResolvedValueOnce(baseProject)
      .mockResolvedValueOnce(uploadedProject)
      .mockResolvedValueOnce(uploadedProject);
    journeyApi.getReview.mockResolvedValue(reviewReady);
    journeyApi.uploadFloorplanForFloor.mockResolvedValue(uploadedProject.active_upload);

    render(<PlanJourney projectId="project-1" />);

    const input = await screen.findByLabelText("File for Planta baja");
    const file = new File(["floorplan"], "floorplan.png", { type: "image/png" });
    fireEvent.change(input, { target: { files: [file] } });
    fireEvent.click(screen.getByText("Save Planta baja file"));

    expect(await screen.findByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirm plan and continue" })).toBeInTheDocument();
    await waitFor(() =>
      expect(journeyApi.uploadFloorplanForFloor).toHaveBeenCalledWith("project-1", "floor-0", file, {
        actor: null,
        entryContext: "self_serve",
      }),
    );
  });

  it("polls an active planner run before loading review", async () => {
    let resolvePlannerRun!: (value: unknown) => void;
    journeyApi.getProject.mockResolvedValueOnce(processingProject).mockResolvedValueOnce(uploadedProject);
    journeyApi.getPlannerRun.mockReturnValue(
      new Promise((resolve) => {
        resolvePlannerRun = resolve;
      }),
    );
    journeyApi.getReview.mockResolvedValue(reviewReady);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByText("Analyzing floorplan.")).toBeInTheDocument();
    await waitFor(() =>
      expect(journeyApi.getPlannerRun).toHaveBeenCalledWith("run-1", {
        actor: null,
        entryContext: "self_serve",
      }),
    );
    resolvePlannerRun({
      planner_run_id: "run-1",
      project_id: "project-1",
      status: "succeeded",
      phase: "completed",
      progress: 1,
      error_code: null,
      error_message: null,
      started_at: "2026-06-09T00:00:00Z",
      finished_at: "2026-06-09T00:00:02Z",
      artifacts: [],
    });
    await waitFor(() => expect(journeyApi.getProject).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Does the detected plan match your home?")).toBeInTheDocument();
  });

  it("keeps future wizard steps disabled in the live shell", async () => {
    journeyApi.getProject.mockResolvedValue(baseProject);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByLabelText("File for Planta baja")).toBeInTheDocument();
    expect(screen.getByTestId("wizard-nav-qualification")).toBeEnabled();
    expect(screen.getByTestId("wizard-nav-upload")).toBeEnabled();
    expect(screen.getByTestId("wizard-nav-plan-validation")).toBeDisabled();
  });

  it("auto-opens self-serve visual guidance once for the current project step", async () => {
    journeyApi.getProject.mockResolvedValue(baseProject);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("dialog", { name: /floorplan/i })).toBeInTheDocument();
    expect(journeyApi.trackEvent).toHaveBeenCalledWith(
      "wizard_help_opened",
      expect.objectContaining({
        asset_id: "upload-floor-plan",
        asset_kind: "svg_motion",
        entry_context: "self_serve",
        opened_from: "auto_modal",
        project_id: "project-1",
        step: "upload",
      }),
    );

    fireEvent.click(screen.getByRole("button", { name: "Close example" }));

    await waitFor(() =>
      expect(screen.queryByRole("dialog", { name: /floorplan/i })).not.toBeInTheDocument(),
    );
    expect(window.localStorage.getItem("floorplan2.visualGuidance.dismissed:project-1:upload")).toBe("true");
  });

  it("keeps seen self-serve guidance closed but available manually", async () => {
    window.localStorage.setItem("floorplan2.visualGuidance.dismissed:project-1:upload", "true");
    journeyApi.getProject.mockResolvedValue(baseProject);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("heading", { level: 1, name: "Upload the floorplan" })).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.queryByRole("dialog", { name: /floorplan/i })).not.toBeInTheDocument(),
    );

    fireEvent.click(screen.getByRole("button", { name: "View example" }));

    expect(await screen.findByRole("dialog", { name: /floorplan/i })).toBeInTheDocument();
    expect(journeyApi.trackEvent).toHaveBeenCalledWith(
      "wizard_help_opened",
      expect.objectContaining({
        asset_id: "upload-floor-plan",
        opened_from: "manual_modal",
        project_id: "project-1",
        step: "upload",
      }),
    );
  });

  it("keeps assisted-sales upload guidance collapsed until opened", async () => {
    window.localStorage.setItem(
      "floorplan_sales_actor",
      JSON.stringify({ role: "sales", email: "seller@example.test" }),
    );
    journeyApi.getProject.mockResolvedValue({ ...baseProject, entry_context: "assisted_sales" });

    render(<PlanJourney expectedEntryContext="assisted_sales" projectId="project-1" />);

    const openHelp = await screen.findByRole("button", { name: "Open visual help" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 3, name: "Add a clear floorplan" })).not.toBeInTheDocument();

    fireEvent.click(openHelp);

    expect(screen.getByRole("heading", { level: 3, name: "Add a clear floorplan" })).toBeInTheDocument();
    expect(journeyApi.trackEvent).toHaveBeenCalledWith(
      "wizard_help_opened",
      expect.objectContaining({
        asset_id: "upload-floor-plan",
        asset_kind: "svg_motion",
        entry_context: "assisted_sales",
        opened_from: "drawer",
        project_id: "project-1",
        step: "upload",
      }),
    );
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

  it("routes plan validation through room naming before main entry", async () => {
    journeyApi.getProject.mockResolvedValue(uploadedProject);
    journeyApi.getReview.mockResolvedValue(reviewReady);
    journeyApi.saveReviewMarkers.mockResolvedValue(reviewReady);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeInTheDocument();
    const continueButton = screen.getByRole("button", { name: "Confirm plan and continue" });
    await waitFor(() => expect(continueButton).toBeEnabled());
    fireEvent.click(continueButton);

    expect(await screen.findByRole("heading", { level: 1, name: "Name the rooms" })).toBeInTheDocument();
    const roomButton = screen.getByRole("button", { name: "Continue to main door" });
    await waitFor(() => expect(roomButton).toBeEnabled());
    fireEvent.click(roomButton);

    expect(await screen.findByRole("heading", { level: 1, name: "Mark the main door" })).toBeInTheDocument();
  });

  it("does not show or block on room-name validation during plan validation", async () => {
    journeyApi.getProject.mockResolvedValue(uploadedProject);
    journeyApi.getReview.mockResolvedValue(reviewPlanCheckRoomNameBlockers);
    journeyApi.saveReviewMarkers.mockResolvedValue(reviewPlanCheckRoomNameBlockers);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeInTheDocument();
    expect(screen.getByText("No blocking plan problems")).toBeInTheDocument();
    expect(screen.queryByText("No room names")).not.toBeInTheDocument();
    expect(screen.queryByText("Planta baja still needs required room names before continuing.")).not.toBeInTheDocument();
    expect(screen.queryByText("Room name is required for room_1.")).not.toBeInTheDocument();
    expect(screen.queryByText("Required room names")).not.toBeInTheDocument();

    const continueButton = screen.getByRole("button", { name: "Confirm plan and continue" });
    await waitFor(() => expect(continueButton).toBeEnabled());
    fireEvent.click(continueButton);

    expect(await screen.findByRole("heading", { level: 1, name: "Name the rooms" })).toBeInTheDocument();
    expect(journeyApi.saveReviewMarkers).toHaveBeenNthCalledWith(
      1,
      "project-1",
      { current_step: "plan-validation", struct_patch_json: [] },
      { actor: null, entryContext: "self_serve" },
    );
    expect(journeyApi.saveReviewMarkers).toHaveBeenNthCalledWith(
      2,
      "project-1",
      { current_step: "room-naming", struct_patch_json: [] },
      { actor: null, entryContext: "self_serve" },
    );
  });

  it("shows required room-name errors in the room names step without using examples as values", async () => {
    journeyApi.getProject.mockResolvedValue(roomNamingProject);
    journeyApi.getReview.mockResolvedValue(reviewMissingRoomNames);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("heading", { level: 1, name: "Name the rooms" })).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "View example" }));
    expect(await screen.findByRole("dialog", { name: "Name the rooms" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close example" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());

    const input = await screen.findByLabelText("Area 1 room name");
    expect(input).toHaveValue("");
    expect(input).toHaveAttribute("placeholder", "e.g. Bedroom");
    expect(screen.queryByText(/Detected room/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Inferred room/i)).not.toBeInTheDocument();
    expect(screen.getByText("Room name is required.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue to main door" })).toBeDisabled();
  });

  it("autosaves room names through review PATCH", async () => {
    journeyApi.getProject.mockResolvedValue(roomNamingProject);
    journeyApi.getReview.mockResolvedValue(reviewMissingRoomNames);
    journeyApi.saveReviewMarkers.mockResolvedValue({
      ...reviewMissingRoomNames,
      room_candidates: [{ ...reviewMissingRoomNames.room_candidates[0], name: "Kitchen" }],
      room_names_json: [{ room_key: "room_1", source: "detected", raw_id: 1, name: "Kitchen" }],
      validation: {
        ...reviewMissingRoomNames.validation,
        blocking_errors: [],
        field_errors: {},
        checklist: [
          {
            id: "room_names_required",
            label: "Required room names",
            ok: true,
            blocks_proposal: true,
          },
          {
            id: "room_names_unique",
            label: "Unique room names",
            ok: true,
            blocks_proposal: true,
          },
        ],
        approval_allowed: false,
      },
    });

    render(<PlanJourney projectId="project-1" />);

    const input = await screen.findByLabelText("Area 1 room name");
    fireEvent.change(input, { target: { value: "Kitchen" } });

    await waitFor(() =>
      expect(journeyApi.saveReviewMarkers).toHaveBeenCalledWith(
        "project-1",
        {
          current_step: "room-naming",
          room_names_json: [{ room_key: "room_1", source: "detected", raw_id: 1, name: "Kitchen" }],
        },
        { actor: null, entryContext: "self_serve" },
      ),
    );
  });

  it("shows duplicate room-name errors and highlights the selected room", async () => {
    journeyApi.getProject.mockResolvedValue(roomNamingProject);
    journeyApi.getReview.mockResolvedValue(reviewTwoMissingRoomNames);
    journeyApi.saveReviewMarkers.mockResolvedValue(reviewTwoMissingRoomNames);

    render(<PlanJourney projectId="project-1" />);

    const firstInput = await screen.findByLabelText("Area 1 room name");
    const secondInput = await screen.findByLabelText("Area 2 room name");
    const matrix = screen.getByRole("img", { name: "Room naming floorplan" });

    expect(matrix).toHaveAttribute("data-highlighted-room", "detected:1");
    fireEvent.focus(secondInput);
    expect(matrix).toHaveAttribute("data-highlighted-room", "detected:2");

    fireEvent.change(firstInput, { target: { value: "Hall" } });
    fireEvent.change(secondInput, { target: { value: " hall " } });

    expect(screen.getAllByText("Room name must be unique.")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Continue to main door" })).toBeDisabled();
  });

  it("creates assisted checkout links through the sales-only endpoint", async () => {
    window.localStorage.setItem(
      "floorplan_sales_actor",
      JSON.stringify({ role: "sales", email: "seller@example.test" }),
    );
    journeyApi.getProject.mockResolvedValue(assistedProposalProject);
    journeyApi.listProposals.mockResolvedValue({ project_id: "project-1", proposals: [recommendedProposal] });
    journeyApi.createKitPriceSnapshot.mockResolvedValue(kitPriceSnapshot);
    journeyApi.createSalesCheckoutLink.mockResolvedValue({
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
    });

    render(<PlanJourney expectedEntryContext="assisted_sales" projectId="project-1" />);

    const continueButton = await screen.findByRole("button", { name: "Continue to checkout" });
    await waitFor(() => expect(continueButton).toBeEnabled());
    fireEvent.click(continueButton);

    const linkButton = await screen.findByRole("button", { name: "Create checkout link" });
    fireEvent.click(linkButton);

    await waitFor(() =>
      expect(journeyApi.createSalesCheckoutLink).toHaveBeenCalledWith(
        { role: "sales", email: "seller@example.test" },
        "project-1",
        "snapshot-1",
      ),
    );
    expect(journeyApi.createCheckoutSession).not.toHaveBeenCalled();
    expect(await screen.findByText(/Checkout link ready:/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copy link" })).toBeInTheDocument();
  });

  it("loads room naming through floor-scoped review APIs for multifloor projects", async () => {
    const floorReview = {
      ...reviewReady,
      review_id: "review-floor-0",
      floor_id: "floor-0",
      artifacts: {
        ...reviewReady.artifacts,
        review_bundle_url: "/storage/review/floor-0-bundle.json",
        review_preview_url: "/storage/review/floor-0-preview.png",
      },
    };
    journeyApi.getProject.mockResolvedValue(multifloorRoomNamingProject);
    journeyApi.getFloorReview.mockImplementation(async (_projectId, floorId) => ({
      ...floorReview,
      floor_id: floorId,
      review_id: `review-${floorId}`,
    }));

    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        version: 1,
        grid_shape: [3, 4],
        cell_size_m: 0.05,
        struct_encoding: {},
        struct: [
          [0, 0, 0, 0],
          [3, 4, 4, 1],
          [0, 4, 4, 4],
        ],
        rooms: [
          [0, 0, 0, 0],
          [0, 1, 1, 0],
          [0, 2, 2, 2],
        ],
        rooms_inferred: [
          [0, 0, 0, 0],
          [0, 0, 0, 0],
          [0, 0, 0, 0],
        ],
      }),
    }) as typeof fetch;

    render(<PlanJourney projectId="project-1" />);

    await waitFor(() =>
      expect(journeyApi.getFloorReview).toHaveBeenCalledWith("project-1", "floor-0", {
        actor: null,
        entryContext: "self_serve",
      }),
    );
    expect(journeyApi.getFloorReview).toHaveBeenCalledWith("project-1", "floor-1", {
      actor: null,
      entryContext: "self_serve",
    });
    expect(journeyApi.getReview).not.toHaveBeenCalled();
    expect(await screen.findByRole("tab", { name: /Planta baja/i })).toBeInTheDocument();
  });


  it("guides multifloor room naming to the next incomplete floor", async () => {
    const floor0Review = roomNamingReviewForFloor("floor-0", ["Living", "Kitchen"]);
    const floor1Review = roomNamingReviewForFloor("floor-1", [null, null]);
    journeyApi.getProject.mockResolvedValue(multifloorRoomNamingProject);
    journeyApi.getFloorReview.mockImplementation(async (_projectId, floorId) =>
      floorId === "floor-1" ? floor1Review : floor0Review,
    );
    journeyApi.saveFloorReviewMarkers.mockResolvedValue(floor0Review);

    render(<PlanJourney projectId="project-1" />);

    const nextFloorButton = await screen.findByRole("button", { name: "Save and go to Planta 1" });
    await waitFor(() => expect(nextFloorButton).toBeEnabled());
    fireEvent.click(nextFloorButton);

    await waitFor(() =>
      expect(journeyApi.saveFloorReviewMarkers).toHaveBeenCalledWith(
        "project-1",
        "floor-0",
        expect.objectContaining({ current_step: "room-naming" }),
        { actor: null, entryContext: "self_serve" },
      ),
    );
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /Planta 1/i })).toHaveAttribute("aria-selected", "true"),
    );
  });

  it("blocks duplicate multifloor room names with floor labels", async () => {
    const floor0Review = roomNamingReviewForFloor("floor-0", ["Living", "Kitchen"]);
    const floor1Review = roomNamingReviewForFloor("floor-1", ["Living", "Bedroom"]);
    journeyApi.getProject.mockResolvedValue(multifloorRoomNamingProject);
    journeyApi.getFloorReview.mockImplementation(async (_projectId, floorId) =>
      floorId === "floor-1" ? floor1Review : floor0Review,
    );

    render(<PlanJourney projectId="project-1" />);

    expect(
      await screen.findByText('Duplicate room name "Living" is used by Planta baja Area 1, Planta 1 Area 1.'),
    ).toBeInTheDocument();
    expect(screen.getByText("Room name must be unique across floors.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue to main door" })).toBeDisabled();
  });

  it("reloads plan validation from the active floor planner run and review bundle", async () => {
    const multifloorValidationProject: Project = {
      ...uploadedProject,
      status: "review",
      floor_count: 2,
      global_source_type: "upload",
      main_floor_index: 0,
      active_floor_id: "floor-0",
      floors: [
        {
          floor_id: "floor-0",
          floor_index: 0,
          label: "Planta baja",
          source_type: "upload",
          status: "ready_for_review",
          is_main_floor: true,
          template_id: null,
          active_upload: uploadedProject.active_upload,
          latest_planner_run: {
            planner_run_id: "run-floor-0",
            status: "succeeded",
            phase: "review",
            progress: 1,
            pipeline_version: "mvp",
            error_code: null,
            error_message: null,
          },
          review_id: "review-floor-0",
        },
        {
          floor_id: "floor-1",
          floor_index: 1,
          label: "Planta 1",
          source_type: "upload",
          status: "ready_for_review",
          is_main_floor: false,
          template_id: null,
          active_upload: {
            floorplan_upload_id: "upload-floor-1",
            validation_status: "valid",
            original_filename: "floor-1.png",
            file_size_bytes: 128,
            preview_url: "/storage/uploads/floor-1-preview.png",
          },
          latest_planner_run: {
            planner_run_id: "run-floor-1",
            status: "processing",
            phase: "rasterizing",
            progress: 0.4,
            pipeline_version: "mvp",
            error_code: null,
            error_message: null,
          },
          review_id: "review-floor-1",
        },
      ],
    };
    const floor0Review = {
      ...reviewReady,
      review_id: "review-floor-0",
      planner_run_id: "run-floor-0",
      artifacts: {
        ...reviewReady.artifacts,
        review_bundle_url: "/storage/review/floor-0-bundle.json",
        review_preview_url: "/storage/review/floor-0-preview.png",
      },
    };
    const floor1Review = {
      ...reviewReady,
      review_id: "review-floor-1",
      planner_run_id: "run-floor-1",
      artifacts: {
        ...reviewReady.artifacts,
        review_bundle_url: "/storage/review/floor-1-bundle.json",
        review_preview_url: "/storage/review/floor-1-preview.png",
      },
    };

    journeyApi.getProject.mockResolvedValue(multifloorValidationProject);
    journeyApi.getFloorReview.mockImplementation(async (_projectId, floorId) =>
      floorId === "floor-1" ? floor1Review : floor0Review,
    );
    journeyApi.getPlannerRun.mockResolvedValue({
      planner_run_id: "run-floor-1",
      project_id: "project-1",
      status: "succeeded",
      phase: "completed",
      progress: 1,
      error_code: null,
      error_message: null,
      started_at: "2026-06-09T00:00:00Z",
      finished_at: "2026-06-09T00:00:02Z",
      artifacts: [],
    });

    global.fetch = vi.fn().mockImplementation(async (url: string) => ({
      ok: true,
      json: async () => ({
        version: 1,
        grid_shape: [3, 4],
        cell_size_m: 0.05,
        struct_encoding: {},
        struct: String(url).includes("floor-1")
          ? [
              [0, 0, 0, 0],
              [0, 4, 4, 0],
              [0, 4, 4, 0],
            ]
          : [
              [0, 0, 0, 0],
              [3, 4, 4, 1],
              [0, 4, 4, 4],
            ],
        rooms: [],
        rooms_inferred: [],
      }),
    })) as typeof fetch;

    render(<PlanJourney projectId="project-1" />);

    await waitFor(() =>
      expect(journeyApi.getFloorReview).toHaveBeenCalledWith(
        "project-1",
        "floor-0",
        { actor: null, entryContext: "self_serve" },
        "plan-validation",
      ),
    );

    expect(screen.getByLabelText("Detected floorplan")).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: "Roboflow result preview" })).not.toBeInTheDocument();
    expect(screen.queryByText("Roboflow result")).not.toBeInTheDocument();
    const originalPreview = await screen.findByRole("img", { name: "Uploaded floorplan reference" });
    expect(originalPreview).toHaveAttribute("src", expect.stringContaining("/storage/uploads/floorplan-preview.png"));

    fireEvent.click(screen.getByRole("tab", { name: /Planta 1/i }));

    await waitFor(() =>
      expect(journeyApi.getPlannerRun).toHaveBeenCalledWith("run-floor-1", {
        actor: null,
        entryContext: "self_serve",
      }),
    );
    await waitFor(() =>
      expect(journeyApi.getFloorReview).toHaveBeenCalledWith(
        "project-1",
        "floor-1",
        { actor: null, entryContext: "self_serve" },
        "plan-validation",
      ),
    );
  });



  it("blocks main-door placement when Planta baja has no door cells", async () => {
    const mainEntryProject: Project = {
      ...multifloorRoomNamingProject,
      current_step: "main-entry",
    };
    const mainReview: Review = {
      ...reviewReady,
      floor_id: "floor-0",
      artifacts: {
        ...reviewReady.artifacts,
        review_bundle_url: "/storage/review/no-door-bundle.json",
      },
    };
    journeyApi.getProject.mockResolvedValue(mainEntryProject);
    journeyApi.getFloorReview.mockResolvedValue(mainReview);
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        version: 1,
        grid_shape: [3, 4],
        cell_size_m: 0.05,
        struct_encoding: {},
        struct: [
          [0, 0, 0, 0],
          [0, 4, 4, 1],
          [0, 4, 4, 4],
        ],
        rooms: [],
        rooms_inferred: [],
      }),
    }) as typeof fetch;

    render(<PlanJourney projectId="project-1" />);

    expect(
      await screen.findByText("Planta baja needs at least one door before continuing. Mark a door in Plan Check."),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Back to Plan Check" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeInTheDocument();
  });


  it("shows edit-only validation for drawn multifloor projects", async () => {
    const drawnValidationProject: Project = {
      ...uploadedProject,
      status: "review",
      floor_count: 2,
      global_source_type: "drawn",
      latest_planner_run: null,
      active_floor_id: "floor-0",
      floors: [
        {
          floor_id: "floor-0",
          floor_index: 0,
          label: "Planta baja",
          source_type: "drawn",
          status: "ready_for_review",
          is_main_floor: true,
          template_id: null,
          active_upload: null,
          latest_planner_run: {
            planner_run_id: "run-floor-0",
            status: "succeeded",
            phase: "completed",
            progress: 1,
            pipeline_version: "drawn",
            error_code: null,
            error_message: null,
          },
          review_id: "review-floor-0",
        },
        {
          floor_id: "floor-1",
          floor_index: 1,
          label: "Planta 1",
          source_type: "drawn",
          status: "ready_for_review",
          is_main_floor: false,
          template_id: null,
          active_upload: null,
          latest_planner_run: {
            planner_run_id: "run-floor-1",
            status: "succeeded",
            phase: "completed",
            progress: 1,
            pipeline_version: "drawn",
            error_code: null,
            error_message: null,
          },
          review_id: "review-floor-1",
        },
      ],
    };
    const drawnReview = {
      ...reviewReady,
      floorplan_source: "drawn",
      artifacts: {
        ...reviewReady.artifacts,
        review_bundle_url: "/storage/review/floor-0-bundle.json",
      },
    };

    journeyApi.getProject.mockResolvedValue(drawnValidationProject);
    journeyApi.getFloorReview.mockResolvedValue(drawnReview);
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        version: 1,
        grid_shape: [3, 4],
        cell_size_m: 0.05,
        struct_encoding: {},
        struct: [
          [0, 0, 0, 0],
          [3, 4, 4, 1],
          [0, 4, 4, 4],
        ],
        rooms: [],
        rooms_inferred: [],
      }),
    }) as typeof fetch;

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("heading", { level: 2, name: "Check your drawn floorplan" })).toBeInTheDocument();
    expect(screen.getByText("Does your drawn plan match this floor?")).toBeInTheDocument();
    expect(screen.queryByText("Draw your home step by step")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Adjust drawn plan" })).toBeInTheDocument();
  });
});
