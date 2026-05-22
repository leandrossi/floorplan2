import type { ReactNode } from "react";
import styles from "./ui.module.css";

export function Alert({
  children,
  tone = "info",
}: {
  children: ReactNode;
  tone?: "info" | "danger" | "success";
}) {
  return <div className={[styles.alert, styles[tone]].join(" ")}>{children}</div>;
}
