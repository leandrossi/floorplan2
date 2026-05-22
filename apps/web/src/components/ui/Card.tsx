import type { ReactNode } from "react";
import styles from "./ui.module.css";

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return <section className={[styles.card, className].filter(Boolean).join(" ")}>{children}</section>;
}
