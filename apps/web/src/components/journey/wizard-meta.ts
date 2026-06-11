import { journeySteps, stepIndex, type JourneyStep } from "@/lib/flow";

export type WizardStepMeta = {
  id: JourneyStep;
  code: string;
  label: string;
  meta: string;
};

export const wizardStepMeta: WizardStepMeta[] = journeySteps.map((step, index) => ({
  id: step.id,
  code: String(index + 1).padStart(2, "0"),
  label: step.label,
  meta: metaForStep(step.id),
}));

export function wizardMetaForStep(step: JourneyStep): WizardStepMeta {
  const index = stepIndex(step);
  return wizardStepMeta[index] ?? wizardStepMeta[0];
}

function metaForStep(step: JourneyStep): string {
  if (step === "plan-validation") return "Canvas";
  if (step === "room-naming") return "Names";
  if (step === "main-entry" || step === "alarm-panel-location" || step === "electric-board") return "Mark";
  if (step === "upload") return "File";
  if (step === "checkout") return "Pay";
  if (step === "confirmation") return "Done";
  return "Step";
}
