import type { Project } from "./types";

export type JourneyStep =
  | "qualification"
  | "upload"
  | "plan-validation"
  | "room-naming"
  | "main-entry"
  | "alarm-panel-location"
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
  { id: "room-naming", label: "Room names" },
  { id: "main-entry", label: "Main door" },
  { id: "alarm-panel-location", label: "Alarm panel" },
  { id: "risk", label: "Diagnosis" },
  { id: "proposals", label: "Recommended kit" },
  { id: "price", label: "Final price" },
  { id: "checkout", label: "Checkout" },
  { id: "confirmation", label: "Confirmation" },
];

export function stepForProject(project: Project): JourneyStep {
  const currentStep = normalizeStep(project.current_step);
  if (project.status === "paid" || currentStep === "confirmation") return "confirmation";
  if (project.status === "checkout_started" || currentStep === "checkout") return "checkout";
  if (project.status === "priced" || project.current_step === "pricing" || currentStep === "price") return "price";
  if (project.selected_proposal_id || project.status === "proposal_ready") return "price";
  if (project.status === "diagnosed" && currentStep === "risk") return "risk";
  if (project.status === "diagnosed") return "proposals";
  if (project.status === "approved") return "risk";
  if (
    project.status === "review" &&
    (currentStep === "room-naming" || currentStep === "main-entry" || currentStep === "alarm-panel-location")
  ) {
    return currentStep;
  }
  if (project.status === "review") return "plan-validation";
  if (project.status === "processing") return "plan-validation";
  if (project.floors.length > 0) return "upload";
  if (project.latest_planner_run) return "plan-validation";
  if (project.status === "uploaded" || project.active_upload) return "plan-validation";
  if (project.status === "qualified" || currentStep === "upload") return "upload";
  if (currentStep === "qualification") return "qualification";
  return "qualification";
}

export function stepIndex(step: JourneyStep): number {
  const canonicalStep = step === "electric-board" ? "alarm-panel-location" : step;
  return journeySteps.findIndex((item) => item.id === canonicalStep);
}

export function previousStep(step: JourneyStep): JourneyStep | null {
  const index = stepIndex(step);
  if (index <= 0) return null;
  return journeySteps[index - 1]?.id ?? null;
}

function normalizeStep(step: string | null): JourneyStep | null {
  if (step === "electric-board") return "alarm-panel-location";
  if (journeySteps.some((item) => item.id === step)) return step as JourneyStep;
  return null;
}
