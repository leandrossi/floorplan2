"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { Alert, Button } from "@/components/ui";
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
      router.push(`/cliente-final/plan/${project.project_id}`);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not start your plan.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className={styles.landingPage}>
      <div className={styles.landingShell} data-watermark="PLAN / START">
        <nav className={styles.landingNav} aria-label="Landing">
          <a className={styles.landingBrand} href="/cliente-final">
            <span className={styles.landingMenu} aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span>
              <strong>Floorplan</strong>
              <span>Protection plan</span>
            </span>
          </a>
          <div className={styles.landingNavMeta}>
            <span>Upload</span>
            <span>Review</span>
            <span>Alarm kit</span>
          </div>
        </nav>
        <div className={styles.landingSequence} aria-hidden="true">
          <span />
          <span />
          <span />
        </div>

        <section className={styles.landingHero}>
          <div className={styles.landingCopy}>
            <div className={styles.eyebrow}>Personalized home protection</div>
            <h1 className={styles.title}>Turn a floorplan into a clear alarm kit.</h1>
            <p className={styles.lead}>
              Upload your plan, review the detected layout, compare protection levels, and continue once your final
              kit price is ready.
            </p>
            <div className={styles.landingActions}>
              <Button onClick={startPlan} disabled={busy}>
                {busy ? "Starting..." : "Start my plan"}
              </Button>
              <span>Layout-matched kit / clear final price</span>
            </div>
            {error ? (
              <div className={styles.landingAlert}>
                <Alert tone="danger">{error}</Alert>
              </div>
            ) : null}
          </div>

          <aside className={styles.landingConsole} aria-label="Alarm kit workflow preview">
            <img
              alt="Generated alarm system over a residential floorplan"
              className={styles.landingHeroImage}
              src="/cover-01-blueprint-ai.png"
            />
          </aside>
        </section>

        <section className={styles.landingProof}>
          <div>
            <span className={styles.eyebrow}>No guesswork</span>
            <strong>Get a kit matched to your actual layout.</strong>
          </div>
          <div>
            <span className={styles.eyebrow}>See every device</span>
            <strong>Review sensors, panel, and siren placement before buying.</strong>
          </div>
          <div>
            <span className={styles.eyebrow}>Checkout with confidence</span>
            <strong>Pay only after the final kit and price are confirmed.</strong>
          </div>
        </section>
      </div>
    </main>
  );
}
