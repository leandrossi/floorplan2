import styles from "./Wizard.module.css";

type WizardStatusTone = "default" | "info" | "success" | "danger";

const toneClass: Record<WizardStatusTone, string> = {
  default: "",
  info: styles.infoPill,
  success: styles.successPill,
  danger: styles.dangerPill,
};

export function WizardStatusPill({ label, tone = "default" }: { label: string; tone?: WizardStatusTone }) {
  return <span className={[styles.pill, toneClass[tone]].filter(Boolean).join(" ")}>{label}</span>;
}
