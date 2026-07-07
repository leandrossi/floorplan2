import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";
import type { Project, ProjectFloor } from "@/lib/types";
import { FloorSetupStep } from "./FloorSetupStep";

const floorApi = vi.hoisted(() => ({
  setupFloors: vi.fn(),
  setGlobalFloorSource: vi.fn(),
  getProject: vi.fn(),
  uploadFloorplanForFloor: vi.fn(),
  searchFloorplanForFloor: vi.fn(),
  selectGeneratedFloorplan: vi.fn(),
  processFloorsBatch: vi.fn(),
  createDrawnFloorplanForFloor: vi.fn(),
  getFloorReview: vi.fn(),
  saveDrawnFloorplanGridForFloor: vi.fn(),
  trackEvent: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, api: floorApi };
});

const baseProject: Project = {
  project_id: "project-1",
  status: "qualified",
  current_step: null,
  entry_context: "self_serve",
  selected_proposal_id: null,
  selected_security_level: null,
  qualification: null,
  floor_count: 0,
  global_source_type: null,
  main_floor_index: 0,
  floors: [],
  active_floor_id: null,
  active_upload: null,
  latest_planner_run: null,
  available_artifacts: [],
};

const floorRows = (count: number): ProjectFloor[] =>
  Array.from({ length: count }, (_, index) => ({
    floor_id: `floor-${index}`,
    floor_index: index,
    label: index === 0 ? "Planta baja" : `Planta ${index}`,
    source_type: null,
    status: "pending_source",
    is_main_floor: index === 0,
    template_id: null,
    active_upload: null,
    latest_planner_run: null,
    review_id: null,
  }));


const uploadSummary = (floorId: string, originalFilename: string) => ({
  floorplan_upload_id: `upload-${floorId}`,
  validation_status: "valid",
  original_filename: originalFilename,
  file_size_bytes: 128,
  mime_type: "image/png",
  source_url: `/api/storage/uploads/${originalFilename}`,
  preview_url: `/api/storage/uploads/${originalFilename}`,
});
const multifloorProject: Project = {
  ...baseProject,
  floor_count: 2,
  main_floor_index: 0,
  global_source_type: "generated",
  active_floor_id: "floor-0",
  floors: [
    {
      floor_id: "floor-0",
      floor_index: 0,
      label: "Planta baja",
      source_type: "generated",
      status: "pending_source",
      is_main_floor: true,
      template_id: null,
      active_upload: null,
      latest_planner_run: null,
      review_id: null,
    },
    {
      floor_id: "floor-1",
      floor_index: 1,
      label: "Planta 1",
      source_type: "generated",
      status: "pending_source",
      is_main_floor: false,
      template_id: null,
      active_upload: null,
      latest_planner_run: null,
      review_id: null,
    },
  ],
};

describe("FloorSetupStep", () => {
  const onError = vi.fn();
  const onRefresh = vi.fn().mockResolvedValue(undefined);

  beforeEach(() => {
    vi.clearAllMocks();
    floorApi.setupFloors.mockImplementation(async (_projectId, body) => ({
      floor_count: body.floor_count,
      global_source_type: null,
      main_floor_index: 0,
      floors: floorRows(body.floor_count),
    }));
    floorApi.setGlobalFloorSource.mockImplementation(async (_projectId, sourceType) => ({
      floor_count: 2,
      global_source_type: sourceType,
      main_floor_index: 0,
      floors: floorRows(2).map((floor) => ({ ...floor, source_type: sourceType })),
    }));
    floorApi.getProject.mockResolvedValue(multifloorProject);
    floorApi.searchFloorplanForFloor.mockResolvedValue({
      search_id: "search-1",
      limit: 10,
      total_candidates_found: 1,
      variants_returned: 1,
      coverage_status: "partial",
      candidates: [
        {
          candidate_id: "candidate-1",
          rank: 1,
          sample_id: "high_quality/13137",
          preview_url: "/api/cubicasa-floorplans/high_quality%2F13137/preview",
          preview_urls: [
            "/api/cubicasa-floorplans/high_quality%2F13137/preview",
            "/api/cubicasa-floorplans/high_quality%2F13137/preview?floor=2",
          ],
          sample_floor_count: 2,
          match_quality: "exact",
        },
      ],
    });
    floorApi.selectGeneratedFloorplan.mockResolvedValue({});
    floorApi.processFloorsBatch.mockResolvedValue({});
    floorApi.uploadFloorplanForFloor.mockResolvedValue({});
    floorApi.createDrawnFloorplanForFloor.mockImplementation(async (_projectId, floorId) => ({
      floor_id: floorId,
      floor_index: floorId === "floor-0" ? 0 : 1,
      label: floorId === "floor-0" ? "Planta baja" : "Planta 1",
      source_type: "drawn",
      status: "pending_source",
      is_main_floor: floorId === "floor-0",
      template_id: null,
      active_upload: null,
      latest_planner_run: {
        planner_run_id: `run-${floorId}`,
        status: "succeeded",
        phase: "completed",
        progress: 1,
        pipeline_version: "drawn",
        error_code: null,
        error_message: null,
      },
      review_id: null,
    }));
    floorApi.getFloorReview.mockResolvedValue({
      artifacts: { review_bundle_url: "/storage/review/floor-0-bundle.json" },
    });
    floorApi.saveDrawnFloorplanGridForFloor.mockResolvedValue({
      cell_size_m: 0.05,
      grid_shape: [3, 3],
      estimated_width_m: 1,
      estimated_height_m: 1,
      review_bundle_artifact_id: "artifact-1",
      review_bundle_url: "/storage/review/floor-0-bundle.json",
    });
    floorApi.trackEvent.mockResolvedValue(undefined);
  });

  it("shows floor count first and defaults to 1", async () => {
    render(<FloorSetupStep project={baseProject} actor={null} onError={onError} onRefresh={onRefresh} />);
    expect(screen.getByRole("heading", { name: "How many floors does your home have?" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() =>
      expect(floorApi.setupFloors).toHaveBeenCalledWith(
        "project-1",
        { floor_count: 1, main_floor_index: 0 },
        { actor: null, entryContext: "self_serve" },
      ),
    );
  });

  it("calls setupFloors when floor count is confirmed", async () => {
    render(<FloorSetupStep project={baseProject} actor={null} onError={onError} onRefresh={onRefresh} />);

    fireEvent.click(screen.getByRole("button", { name: "2" }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));

    await waitFor(() =>
      expect(floorApi.setupFloors).toHaveBeenCalledWith(
        "project-1",
        { floor_count: 2, main_floor_index: 0 },
        { actor: null, entryContext: "self_serve" },
      ),
    );
  });

  it("calls setGlobalFloorSource when Floor plan catalog is chosen", async () => {
    render(
      <FloorSetupStep
        project={{ ...baseProject, floors: floorRows(2), floor_count: 2 }}
        actor={null}
        onError={onError}
        onRefresh={onRefresh}
      />,
    );

    fireEvent.click(screen.getByRole("tab", { name: "Floor plan catalog" }));

    await waitFor(() =>
      expect(floorApi.setGlobalFloorSource).toHaveBeenCalledWith("project-1", "generated", {
        actor: null,
        entryContext: "self_serve",
      }),
    );
  });

  it("uploads each floor sequentially with a fresh file input", async () => {
    const uploadProject: Project = {
      ...multifloorProject,
      global_source_type: "upload",
      floors: multifloorProject.floors.map((floor) => ({ ...floor, source_type: "upload" })),
    };
    const groundUpload = uploadSummary("floor-0", "ground-floor.png");
    const firstFloorUpload = uploadSummary("floor-1", "first-floor.png");
    floorApi.getProject
      .mockResolvedValueOnce({
        ...uploadProject,
        floors: [
          { ...uploadProject.floors[0], status: "source_configured", active_upload: groundUpload },
          uploadProject.floors[1],
        ],
      })
      .mockResolvedValueOnce({
        ...uploadProject,
        floors: [
          { ...uploadProject.floors[0], status: "source_configured", active_upload: groundUpload },
          { ...uploadProject.floors[1], status: "source_configured", active_upload: firstFloorUpload },
        ],
      });

    render(<FloorSetupStep project={uploadProject} actor={null} onError={onError} onRefresh={onRefresh} />);

    const groundFile = new File(["ground"], "ground-floor.png", { type: "image/png" });
    fireEvent.change(screen.getByLabelText(/File for Planta baja/i), { target: { files: [groundFile] } });
    fireEvent.click(screen.getByRole("button", { name: "Save Planta baja file" }));

    await waitFor(() =>
      expect(floorApi.uploadFloorplanForFloor).toHaveBeenCalledWith("project-1", "floor-0", groundFile, {
        actor: null,
        entryContext: "self_serve",
      }),
    );
    expect(await screen.findByText("Saved: ground-floor.png")).toBeInTheDocument();
    expect(await screen.findByLabelText(/File for Planta 1/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Save Planta 1 file" }));
    expect(onError).toHaveBeenCalledWith("Choose a file for Planta 1.");
    expect(floorApi.uploadFloorplanForFloor).toHaveBeenCalledTimes(1);

    const firstFloorFile = new File(["first"], "first-floor.png", { type: "image/png" });
    fireEvent.change(screen.getByLabelText(/File for Planta 1/i), { target: { files: [firstFloorFile] } });
    fireEvent.click(screen.getByRole("button", { name: "Save Planta 1 file" }));

    await waitFor(() =>
      expect(floorApi.uploadFloorplanForFloor).toHaveBeenCalledWith("project-1", "floor-1", firstFloorFile, {
        actor: null,
        entryContext: "self_serve",
      }),
    );
  });

  it("searches catalog with floor_profiles and renders multi-floor previews", async () => {
    render(<FloorSetupStep project={multifloorProject} actor={null} onError={onError} onRefresh={onRefresh} />);

    expect(screen.getByRole("heading", { name: "Ground floor" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Floor 1" })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Ground floor" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() =>
      expect(floorApi.searchFloorplanForFloor).toHaveBeenCalledWith(
        "project-1",
        "floor-0",
        {
          floor_profiles: expect.arrayContaining([
            expect.objectContaining({
              dormitorios: 2,
              banos: 1,
              cocina: 1,
              living_comedor: 1,
            }),
            expect.objectContaining({
              dormitorios: 2,
              banos: 1,
              cocina: 0,
              living_comedor: 0,
              lavadero: 0,
              cochera: 0,
              otros: 0,
            }),
          ]),
        },
        { actor: null, entryContext: "self_serve" },
      ),
    );
    expect(await screen.findByRole("img", { name: "Candidate 1, Ground floor, exact match" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Candidate 1, Floor 1, exact match" })).toBeInTheDocument();
  });

  it("shows similar plans when exact catalog matches are unavailable", async () => {
    floorApi.searchFloorplanForFloor.mockResolvedValue({
      search_id: "search-1",
      limit: 10,
      total_candidates_found: 12,
      variants_returned: 2,
      coverage_status: "similar",
      candidates: [
        {
          candidate_id: "candidate-1",
          rank: 1,
          sample_id: "high_quality/4697",
          preview_url: "/api/cubicasa-floorplans/high_quality%2F4697/preview",
          preview_urls: [
            "/api/cubicasa-floorplans/high_quality%2F4697/preview",
            "/api/cubicasa-floorplans/high_quality%2F4697/preview?floor=2",
          ],
          sample_floor_count: 2,
          match_quality: "very_close",
          match_explanation: "Difiere en dormitorios 3 vs 2 pedidos.",
        },
      ],
    });
    render(<FloorSetupStep project={multifloorProject} actor={null} onError={onError} onRefresh={onRefresh} />);

    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByText(/couldn't find an exact match/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Use this plan" })).toBeInTheDocument();
    expect(screen.getByText(/Difiere en dormitorios 3 vs 2 pedidos/i)).toBeInTheDocument();
  });

  it("reports search errors to onError", async () => {
    floorApi.searchFloorplanForFloor.mockRejectedValueOnce("failed");
    render(<FloorSetupStep project={multifloorProject} actor={null} onError={onError} onRefresh={onRefresh} />);

    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => expect(onError).toHaveBeenCalledWith("We couldn't search the catalog."));
  });

  it("shows batch CTA when every floor is configured", async () => {
    render(
      <FloorSetupStep
        project={{
          ...multifloorProject,
          global_source_type: "upload",
          floors: multifloorProject.floors.map((floor) => ({
            ...floor,
            source_type: "upload",
            status: "source_configured",
          })),
        }}
        actor={null}
        onError={onError}
        onRefresh={onRefresh}
      />,
    );

    expect(screen.getByRole("status")).toHaveTextContent("2 of 2 floors configured");
    fireEvent.click(screen.getByRole("button", { name: "Analyze floorplans" }));

    await waitFor(() =>
      expect(floorApi.processFloorsBatch).toHaveBeenCalledWith("project-1", {
        actor: null,
        entryContext: "self_serve",
      }),
    );
  });

  it("shows sequential floor upload status cards", () => {
    render(
      <FloorSetupStep
        project={{
          ...multifloorProject,
          global_source_type: "upload",
          floors: [
            {
              ...multifloorProject.floors[0],
              source_type: "upload",
              status: "source_configured",
              active_upload: uploadSummary("floor-0", "ground-floor.png"),
            },
            { ...multifloorProject.floors[1], source_type: "upload", status: "pending_source" },
          ],
        }}
        actor={null}
        onError={onError}
        onRefresh={onRefresh}
      />,
    );

    expect(screen.queryByRole("tab", { name: /Planta baja/i })).not.toBeInTheDocument();
    expect(screen.getByText("Saved: ground-floor.png")).toBeInTheDocument();
    expect(screen.getByLabelText(/File for Planta 1/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save Planta 1 file" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("1 of 2 floors configured");
    expect(screen.queryByRole("button", { name: "Analyze floorplans" })).not.toBeInTheDocument();
  });

  it("maps batch API errors to floor-specific messages", async () => {
    floorApi.processFloorsBatch.mockRejectedValueOnce(
      new ApiError("Conflict", 409, {
        detail: {
          message: "Processing failed for Planta 1.",
          blocking_floor_ids: ["floor-1"],
        },
      }),
    );
    render(
      <FloorSetupStep
        project={{
          ...multifloorProject,
          global_source_type: "upload",
          floors: multifloorProject.floors.map((floor) => ({
            ...floor,
            source_type: "upload",
            status: "source_configured",
          })),
        }}
        actor={null}
        onError={onError}
        onRefresh={onRefresh}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Analyze floorplans" }));

    await waitFor(() =>
      expect(onError).toHaveBeenCalledWith("Processing failed for Planta 1. (Planta 1)"),
    );
  });

  it("shows retry CTA after partial batch progress", async () => {
    render(
      <FloorSetupStep
        project={{
          ...multifloorProject,
          global_source_type: "upload",
          floors: [
            { ...multifloorProject.floors[0], source_type: "upload", status: "ready_for_review" },
            { ...multifloorProject.floors[1], source_type: "upload", status: "source_configured" },
          ],
        }}
        actor={null}
        onError={onError}
        onRefresh={onRefresh}
      />,
    );

    expect(screen.getByRole("status")).toHaveTextContent("1 of 2 floors analyzed");
    expect(screen.getByRole("button", { name: "Retry analyzing floorplans" })).toBeInTheDocument();
  });

  it("refreshes floors after a partial batch failure", async () => {
    floorApi.processFloorsBatch.mockRejectedValueOnce(
      new ApiError("Conflict", 409, {
        detail: {
          message: "Processing failed for Planta 1.",
          blocking_floor_ids: ["floor-1"],
          processed_floor_ids: ["floor-0"],
        },
      }),
    );
    floorApi.getProject.mockResolvedValueOnce({
      ...multifloorProject,
      global_source_type: "upload",
      floors: [
        { ...multifloorProject.floors[0], source_type: "upload", status: "ready_for_review" },
        { ...multifloorProject.floors[1], source_type: "upload", status: "source_configured" },
      ],
    });

    render(
      <FloorSetupStep
        project={{
          ...multifloorProject,
          global_source_type: "upload",
          floors: multifloorProject.floors.map((floor) => ({
            ...floor,
            source_type: "upload",
            status: "source_configured",
          })),
        }}
        actor={null}
        onError={onError}
        onRefresh={onRefresh}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Analyze floorplans" }));

    await waitFor(() => expect(floorApi.getProject).toHaveBeenCalled());
    expect(await screen.findByRole("button", { name: "Retry analyzing floorplans" })).toBeInTheDocument();
    expect(screen.getByText(/Processing failed for Planta 1/i)).toBeInTheDocument();
  });

  it("auto-advances single-floor generated projects to plan validation", async () => {
    const singleFloorProject: Project = {
      ...baseProject,
      floor_count: 1,
      global_source_type: "generated",
      floors: [
        {
          floor_id: "floor-0",
          floor_index: 0,
          label: "Planta baja",
          source_type: "generated",
          status: "pending_source",
          is_main_floor: true,
          template_id: null,
          active_upload: null,
          latest_planner_run: null,
          review_id: null,
        },
      ],
    };
    floorApi.getProject.mockResolvedValue({
      ...singleFloorProject,
      floors: [{ ...singleFloorProject.floors[0], status: "ready_for_review" }],
    });

    render(<FloorSetupStep project={singleFloorProject} actor={null} onError={onError} onRefresh={onRefresh} />);
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => expect(floorApi.searchFloorplanForFloor).toHaveBeenCalled());
    fireEvent.click(await screen.findByRole("button", { name: "Use this plan" }));

    await waitFor(() => expect(floorApi.selectGeneratedFloorplan).toHaveBeenCalled());
    await waitFor(() => expect(onRefresh).toHaveBeenCalledWith({ step: "plan-validation" }));
  });

  it("shows a floor-specific error when upload is submitted without a file", async () => {
    render(<FloorSetupStep project={{ ...multifloorProject, global_source_type: "upload" }} actor={null} onError={onError} onRefresh={onRefresh} />);

    fireEvent.click(screen.getByRole("button", { name: "Save Planta baja file" }));

    expect(onError).toHaveBeenCalledWith("Choose a file for Planta baja.");
  });

  it("opens the inline draw workspace after preparing a canvas", async () => {
    const fetchMock = vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        struct: [
          [0, 0, 0],
          [0, 0, 0],
          [0, 0, 0],
        ],
      }),
    } as Response);

    render(
      <FloorSetupStep
        project={{
          ...multifloorProject,
          global_source_type: "drawn",
          floors: multifloorProject.floors.map((floor) => ({ ...floor, source_type: "drawn" })),
        }}
        actor={null}
        onError={onError}
        onRefresh={onRefresh}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Draw Planta baja" }));

    await waitFor(() =>
      expect(floorApi.createDrawnFloorplanForFloor).toHaveBeenCalledWith(
        "project-1",
        "floor-0",
        "medium",
        { actor: null, entryContext: "self_serve" },
      ),
    );
    expect(await screen.findByText(/Draw Planta baja step by step/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next step" })).toBeDisabled();

    fetchMock.mockRestore();
  });
});
