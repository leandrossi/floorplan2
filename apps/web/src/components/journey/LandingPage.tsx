"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { Alert, Button, Card } from "@/components/ui";
import styles from "./Journey.module.css";

export function LandingPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function startPlan() {
    setBusy(true);
    setError(null);
    try {
      const project = await api.createProject();
      void api.trackEvent("web_landing_cta_clicked", { project_id: project.project_id });
      router.push(`/plan/${project.project_id}`);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not start your plan.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page-shell">
      <div className={styles.hero}>
        <section>
          <div className={styles.eyebrow}>Personalized home protection</div>
          <h1 className={styles.title}>Turn a floorplan into a clear alarm kit.</h1>
          <p className={styles.lead}>
            Upload your plan, review the detected layout, compare protection levels, and continue to checkout
            only after the backend has produced a final kit price.
          </p>
          <div className={styles.actions}>
            <Button onClick={startPlan} disabled={busy}>
              {busy ? "Starting..." : "Start my plan"}
            </Button>
          </div>
          {error ? <Alert tone="danger">{error}</Alert> : null}
        </section>

        <Card className={styles.heroCard}>
          <div>
            <div className={styles.eyebrow}>What happens</div>
            <h2>Guided, priced, and checkout-ready.</h2>
            <p className={styles.muted}>
              The frontend never calculates prices. It displays the kit snapshot returned by the API and only
              shows confirmation after a paid backend order exists.
            </p>
          </div>
          <div className={styles.metricGrid}>
            <div className={styles.metric}>
              <strong>1</strong>
              Upload
            </div>
            <div className={styles.metric}>
              <strong>2</strong>
              Review
            </div>
            <div className={styles.metric}>
              <strong>3</strong>
              Checkout
            </div>
          </div>
        </Card>
      </div>
    </main>
  );
}
