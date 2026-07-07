import { describe, expect, it } from "vitest";
import { journeySteps, previousStep, stepForProject, stepIndex } from "./flow";
import type { Project } from "./types";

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

describe("stepForProject", () => {
  it("maps API project state to customer journey steps", () => {
    expect(stepForProject({ ...baseProject, status: "started" })).toBe("qualification");
    expect(stepForProject({ ...baseProject, status: "qualified" })).toBe("upload");
    expect(stepForProject({ ...baseProject, status: "processing" })).toBe("plan-validation");
    expect(stepForProject({ ...baseProject, status: "review" })).toBe("plan-validation");
    expect(stepForProject({ ...baseProject, status: "approved" })).toBe("risk");
    expect(stepForProject({ ...baseProject, status: "diagnosed" })).toBe("proposals");
    expect(stepForProject({ ...baseProject, status: "proposal_ready", selected_proposal_id: "proposal-1" })).toBe(
      "price",
    );
    expect(stepForProject({ ...baseProject, status: "checkout_started" })).toBe("checkout");
    expect(stepForProject({ ...baseProject, status: "paid" })).toBe("confirmation");
  });

  it("keeps partial multi-floor uploads on the upload step even when the API exposes active_upload", () => {
    const partialMultifloor: Project = {
      ...baseProject,
      status: "qualified",
      current_step: "upload",
      floor_count: 2,
      global_source_type: "upload",
      active_floor_id: "floor-0",
      active_upload: {
        floorplan_upload_id: "upload-floor-1",
        validation_status: "valid",
        original_filename: "floor-1.png",
        file_size_bytes: 128,
        mime_type: "image/png",
        source_url: "/api/storage/projects/project-1/uploads/upload-floor-1/floor-1.png",
        preview_url: "/api/storage/projects/project-1/uploads/upload-floor-1/preview.png",
      },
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
        {
          floor_id: "floor-1",
          floor_index: 1,
          label: "Planta 1",
          source_type: "upload",
          status: "source_configured",
          is_main_floor: false,
          template_id: null,
          active_upload: {
            floorplan_upload_id: "upload-floor-1",
            validation_status: "valid",
            original_filename: "floor-1.png",
            file_size_bytes: 128,
            mime_type: "image/png",
            source_url: "/api/storage/projects/project-1/uploads/upload-floor-1/floor-1.png",
            preview_url: "/api/storage/projects/project-1/uploads/upload-floor-1/preview.png",
          },
          latest_planner_run: null,
          review_id: null,
        },
      ],
    };

    expect(stepForProject(partialMultifloor)).toBe("upload");
  });

  it("includes canonical review substages in order while keeping the legacy board alias", () => {
    expect(journeySteps.map((step) => step.id)).toEqual([
      "qualification",
      "upload",
      "plan-validation",
      "room-naming",
      "main-entry",
      "alarm-panel-location",
      "risk",
      "proposals",
      "price",
      "checkout",
      "confirmation",
    ]);
    expect(stepIndex("electric-board")).toBe(stepIndex("alarm-panel-location"));
    expect(previousStep("alarm-panel-location")).toBe("main-entry");
  });

  it("maps canonical and legacy current_step values without overriding selected proposals", () => {
    expect(stepForProject({ ...baseProject, status: "review", current_step: "room-naming" })).toBe("room-naming");
    expect(stepForProject({ ...baseProject, status: "review", current_step: "alarm-panel-location" })).toBe(
      "alarm-panel-location",
    );
    expect(stepForProject({ ...baseProject, status: "review", current_step: "electric-board" })).toBe(
      "alarm-panel-location",
    );
    expect(
      stepForProject({
        ...baseProject,
        status: "proposal_ready",
        current_step: "proposals",
        selected_proposal_id: "proposal-1",
      }),
    ).toBe("price");
  });
});
