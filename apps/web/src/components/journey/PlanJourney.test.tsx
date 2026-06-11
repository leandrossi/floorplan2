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
  listProposals: vi.fn(),
  saveReviewMarkers: vi.fn(),
  startPlannerRun: vi.fn(),
  trackEvent: vi.fn(),
  uploadFloorplan: vi.fn(),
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

const roomNamingProject: Project = {
  ...uploadedProject,
  current_step: "room-naming",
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
    await waitFor(() =>
      expect(journeyApi.startPlannerRun).toHaveBeenCalledWith("project-1", "upload-1", {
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

    expect(await screen.findByRole("heading", { level: 1, name: "Upload the floorplan" })).toBeInTheDocument();
    expect(screen.getByTestId("wizard-nav-qualification")).toBeEnabled();
    expect(screen.getByTestId("wizard-nav-upload")).toBeEnabled();
    expect(screen.getByTestId("wizard-nav-plan-validation")).toBeDisabled();
  });

  it("auto-opens self-serve visual guidance once for the current project step", async () => {
    journeyApi.getProject.mockResolvedValue(baseProject);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("dialog", { name: "Add a clear floorplan" })).toBeInTheDocument();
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
      expect(screen.queryByRole("dialog", { name: "Add a clear floorplan" })).not.toBeInTheDocument(),
    );
    expect(window.localStorage.getItem("floorplan2.visualGuidance.dismissed:project-1:upload")).toBe("true");
  });

  it("keeps seen self-serve guidance closed but available manually", async () => {
    window.localStorage.setItem("floorplan2.visualGuidance.dismissed:project-1:upload", "true");
    journeyApi.getProject.mockResolvedValue(baseProject);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("heading", { level: 1, name: "Upload the floorplan" })).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.queryByRole("dialog", { name: "Add a clear floorplan" })).not.toBeInTheDocument(),
    );

    fireEvent.click(screen.getByRole("button", { name: "View example" }));

    expect(await screen.findByRole("dialog", { name: "Add a clear floorplan" })).toBeInTheDocument();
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

  it("does not show room-name blockers on plan validation", async () => {
    journeyApi.getProject.mockResolvedValue(uploadedProject);
    journeyApi.getReview.mockResolvedValue(reviewMissingRoomNames);
    journeyApi.saveReviewMarkers.mockResolvedValue(reviewMissingRoomNames);

    render(<PlanJourney projectId="project-1" />);

    expect(await screen.findByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeInTheDocument();
    expect(screen.getByText("No blocking plan problems")).toBeInTheDocument();
    expect(screen.queryByText("Room name is required for room_1.")).not.toBeInTheDocument();
    expect(screen.queryByText("Required room names")).not.toBeInTheDocument();

    const continueButton = screen.getByRole("button", { name: "Confirm plan and continue" });
    await waitFor(() => expect(continueButton).toBeEnabled());
    fireEvent.click(continueButton);

    expect(await screen.findByRole("heading", { level: 1, name: "Name the rooms" })).toBeInTheDocument();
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
});
