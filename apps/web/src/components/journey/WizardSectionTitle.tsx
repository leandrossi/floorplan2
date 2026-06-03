import type { ReactNode } from "react";
import styles from "./Wizard.module.css";

export function WizardSectionTitle({ subtitle, title }: { title: string; subtitle?: ReactNode }) {
  return (
    <div className={styles.sectionTitle}>
      <h2>{title}</h2>
      {subtitle ? <p>{subtitle}</p> : null}
    </div>
  );
}
