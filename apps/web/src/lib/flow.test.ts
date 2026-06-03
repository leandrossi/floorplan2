import { describe, expect, it } from "vitest";
import { stepForProject } from "./flow";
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
});
