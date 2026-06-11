"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, api } from "@/lib/api";
import { getSalesActor } from "@/lib/salesAuth";
import { Alert, Loading } from "@/components/ui";
import styles from "./Journey.module.css";

export function LegacyPlanRedirect({ projectId }: { projectId: string }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function resolveContext() {
      try {
        const actor = getSalesActor();
        const project = await api.getProject(projectId, { actor });
        if (cancelled) return;
        router.replace(
          project.entry_context === "assisted_sales"
            ? `/vendedor-alarmas/plan/${project.project_id}`
            : `/cliente-final/plan/${project.project_id}`,
        );
      } catch (exc) {
        if (cancelled) return;
        if (exc instanceof ApiError && exc.status === 403) {
          router.replace(`/vendedor-alarmas/plan/${projectId}`);
          return;
        }
        setError(exc instanceof Error ? exc.message : "Could not open this plan.");
      }
    }

    void resolveContext();
    return () => {
      cancelled = true;
    };
  }, [projectId, router]);

  return (
    <main className={styles.wizardLoading}>
      {error ? <Alert tone="danger">{error}</Alert> : <Loading label="Opening plan" />}
    </main>
  );
}
