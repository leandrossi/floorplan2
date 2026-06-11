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
