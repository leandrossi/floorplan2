import type { Project } from "./types";

export type JourneyStep =
  | "qualification"
  | "upload"
  | "analysis"
  | "review"
  | "risk"
  | "proposals"
  | "price"
  | "checkout"
  | "confirmation";

export const journeySteps: Array<{ id: JourneyStep; label: string }> = [
  { id: "qualification", label: "Home basics" },
  { id: "upload", label: "Floorplan" },
  { id: "analysis", label: "Analysis" },
  { id: "review", label: "Review" },
  { id: "risk", label: "Risk story" },
  { id: "proposals", label: "Protection plan" },
  { id: "price", label: "Final price" },
  { id: "checkout", label: "Checkout" },
  { id: "confirmation", label: "Confirmation" },
];

export function stepForProject(project: Project): JourneyStep {
  if (project.status === "paid" || project.current_step === "confirmation") return "confirmation";
  if (project.status === "checkout_started" || project.current_step === "checkout") return "checkout";
  if (project.status === "priced" || project.current_step === "pricing") return "price";
  if (project.selected_proposal_id || project.status === "proposal_ready") return "price";
  if (project.status === "diagnosed") return "proposals";
  if (project.status === "approved") return "risk";
  if (project.status === "review") return "review";
  if (project.status === "processing" || project.latest_planner_run) return "analysis";
  if (project.status === "uploaded" || project.active_upload) return "analysis";
  if (project.status === "qualified") return "upload";
  return "qualification";
}

export function stepIndex(step: JourneyStep): number {
  return journeySteps.findIndex((item) => item.id === step);
}
