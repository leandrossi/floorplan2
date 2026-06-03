"use client";

import { useState } from "react";
import type { JourneyStep } from "@/lib/flow";
import { Alert, Button, Field, TextInput } from "@/components/ui";
import { WizardSectionTitle } from "./WizardSectionTitle";
import { WizardShell } from "./WizardShell";
import { WizardStatusPill } from "./WizardStatusPill";
import styles from "./Wizard.module.css";

type PreviewStep = Extract<JourneyStep, "upload" | "plan-validation" | "risk">;

const previewCopy: Record<
  PreviewStep,
  { title: string; subtitle: string; watermark: string }
> = {
  upload: {
    title: "Upload the floorplan",
    subtitle: "PNG, JPEG, or PDF. No account required to start.",
    watermark: "PLAN / 02",
  },
  "plan-validation": {
    title: "Guided plan review",
    subtitle: "The plan stays central, with measured tools in the side panel.",
    watermark: "PLAN / 03",
  },
  risk: {
    title: "Risk diagnosis",
    subtitle: "A clear summary before the protection proposal.",
    watermark: "PLAN / 06",
  },
};

export function WizardStylePreview() {
  const [previewStep, setPreviewStep] = useState<PreviewStep>("upload");
  const copy = previewCopy[previewStep];

  return (
    <WizardShell
      currentStep={previewStep}
      onStepSelect={(step) => {
        if (step === "upload" || step === "plan-validation" || step === "risk") setPreviewStep(step);
      }}
      subtitle={copy.subtitle}
      title={copy.title}
      watermark={copy.watermark}
    >
      <p className={styles.previewNotice}>
        Officina-style preview. The live journey on <code>/plan/[projectId]</code> uses the same shell after approval.
      </p>

      {previewStep === "upload" ? <UploadPreview /> : null}
      {previewStep === "plan-validation" ? <ReviewPreview /> : null}
      {previewStep === "risk" ? <RiskPreview /> : null}

      <footer className={styles.previewFooter}>
        Compare this shell with <a href="/admin/catalog">/admin/catalog</a> and{" "}
        <a href="/admin/fulfillment">/admin/fulfillment</a>.
      </footer>
    </WizardShell>
  );
}

function UploadPreview() {
  return (
    <section>
      <WizardSectionTitle
        subtitle="Accepted formats and max size match production."
        title="Floorplan file"
      />
      <form className={styles.form} onSubmit={(event) => event.preventDefault()}>
        <div className={styles.formGrid}>
          <Field label="File name">
            <TextInput readOnly value="lisbon-home.pdf" />
          </Field>
          <Field label="Format">
            <TextInput readOnly value="PDF" />
          </Field>
        </div>
        <Alert tone="info">Tip: use a straight scan with visible borders and good lighting.</Alert>
        <div className={styles.actions}>
          <Button type="button" variant="quiet">
            Back
          </Button>
          <Button type="submit">Upload floorplan</Button>
        </div>
      </form>
    </section>
  );
}

function ReviewPreview() {
  return (
    <div className={styles.reviewConsole}>
      <section className={styles.reviewMain}>
        <WizardSectionTitle
          subtitle="Canvas area without technical grid noise; the page chrome carries the structure."
          title="Floorplan matrix"
        />
        <div className={styles.inspectorHeader}>
          <WizardStatusPill label="Validation in progress" tone="info" />
        </div>
        <div className={styles.canvasPlaceholder}>
          <strong>Matrix viewport</strong>
          <span className={styles.mono}>mock / 24 x 18 cells</span>
        </div>
      </section>
      <aside className={styles.reviewAside}>
        <WizardSectionTitle subtitle="One primary action per screen." title="Tools" />
        <div className={styles.toolSection}>
          <span className={[styles.toolLabel, styles.mono].join(" ")}>Mode</span>
          <div className={styles.segmented}>
            <button className={styles.segmentedActive} type="button">
              Cell
            </button>
            <button type="button">Line</button>
            <button type="button">Area</button>
          </div>
        </div>
        <div className={styles.toolSection}>
          <span className={[styles.toolLabel, styles.mono].join(" ")}>Paint as</span>
          <div className={styles.segmented}>
            <button className={styles.segmentedActive} type="button">
              Wall
            </button>
            <button type="button">Door</button>
            <button type="button">Inside</button>
          </div>
        </div>
        <div className={styles.actions}>
          <Button type="button">Save review</Button>
        </div>
      </aside>
    </div>
  );
}

function RiskPreview() {
  return (
    <div className={styles.riskConsole}>
      <section className={styles.riskNarrative}>
        <WizardSectionTitle
          subtitle="Measured accents: blue for information, terracotta only for critical items."
          title="Risk summary"
        />
        <div className={[styles.statusCard, styles.statusCardInfo].join(" ")}>
          <strong className={styles.mono}>Perimeter exposure</strong>
          <span>Two weak points need attention before the final proposal.</span>
        </div>
        <Alert tone="info">Side windows have no visible barrier on the uploaded plan.</Alert>
        <Alert tone="danger">Main access aligns with an undefined outdoor area.</Alert>
        <div className={styles.actions}>
          <Button type="button" variant="quiet">
            Back to review
          </Button>
          <Button type="button">View proposals</Button>
        </div>
      </section>
    </div>
  );
}
