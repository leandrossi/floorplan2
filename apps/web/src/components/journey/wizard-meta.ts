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
  meta:
    step.id === "plan-validation"
      ? "Canvas"
      : step.id === "main-entry" || step.id === "electric-board"
        ? "Mark"
      : step.id === "upload"
        ? "File"
        : step.id === "checkout"
          ? "Pay"
          : step.id === "confirmation"
            ? "Done"
            : "Step",
}));

export function wizardMetaForStep(step: JourneyStep): WizardStepMeta {
  const index = stepIndex(step);
  return wizardStepMeta[index] ?? wizardStepMeta[0];
}
