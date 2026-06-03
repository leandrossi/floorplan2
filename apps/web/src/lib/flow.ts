import type { Project } from "./types";

export type JourneyStep =
  | "qualification"
  | "upload"
  | "plan-validation"
  | "main-entry"
  | "electric-board"
  | "risk"
  | "proposals"
  | "price"
  | "checkout"
  | "confirmation";

export const journeySteps: Array<{ id: JourneyStep; label: string }> = [
  { id: "qualification", label: "Home basics" },
  { id: "upload", label: "Floorplan" },
  { id: "plan-validation", label: "Plan check" },
  { id: "main-entry", label: "Main door" },
  { id: "electric-board", label: "Electrical board" },
  { id: "risk", label: "Diagnosis" },
  { id: "proposals", label: "Recommended kit" },
  { id: "price", label: "Final price" },
  { id: "checkout", label: "Checkout" },
  { id: "confirmation", label: "Confirmation" },
];

export function stepForProject(project: Project): JourneyStep {
  if (project.status === "paid" || project.current_step === "confirmation") return "confirmation";
  if (project.status === "checkout_started" || project.current_step === "checkout") return "checkout";
  if (project.status === "priced" || project.current_step === "pricing") return "price";
  if (project.selected_proposal_id || project.status === "proposal_ready") return "price";
  if (project.status === "diagnosed" && project.current_step === "risk") return "risk";
  if (project.status === "diagnosed") return "proposals";
  if (project.status === "approved") return "risk";
  if (project.status === "review") return "plan-validation";
  if (project.status === "processing" || project.latest_planner_run) return "plan-validation";
  if (project.status === "uploaded" || project.active_upload) return "plan-validation";
  if (project.status === "qualified") return "upload";
  return "qualification";
}

export function stepIndex(step: JourneyStep): number {
  return journeySteps.findIndex((item) => item.id === step);
}

export function previousStep(step: JourneyStep): JourneyStep | null {
  const index = stepIndex(step);
  if (index <= 0) return null;
  return journeySteps[index - 1]?.id ?? null;
}
