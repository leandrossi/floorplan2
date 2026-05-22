import styles from "./ui.module.css";

export function Loading({ label = "Loading" }: { label?: string }) {
  return <div className={styles.loading}>{label}...</div>;
}
