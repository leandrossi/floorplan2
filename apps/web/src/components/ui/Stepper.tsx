import { journeySteps, stepIndex, type JourneyStep } from "@/lib/flow";
import styles from "./ui.module.css";

export function Stepper({ current }: { current: JourneyStep }) {
  const activeIndex = stepIndex(current);
  return (
    <ol className={styles.stepper} aria-label="Journey progress">
      {journeySteps.map((step, index) => (
        <li
          key={step.id}
          className={[
            styles.stepperItem,
            index === activeIndex ? styles.activeStep : "",
            index < activeIndex ? styles.doneStep : "",
          ]
            .filter(Boolean)
            .join(" ")}
        >
          <span>{index + 1}</span>
          {step.label}
        </li>
      ))}
    </ol>
  );
}
