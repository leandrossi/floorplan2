"use client";

import type { ReactNode } from "react";
import { journeySteps, stepIndex, type JourneyStep } from "@/lib/flow";
import { wizardMetaForStep, wizardStepMeta } from "./wizard-meta";
import styles from "./Wizard.module.css";

type WizardShellProps = {
  children: ReactNode;
  currentStep: JourneyStep;
  subtitle: string;
  title: string;
  maxNavigableStep?: JourneyStep;
  watermark?: string;
  onStepSelect?: (step: JourneyStep) => void;
};

export function WizardShell({
  children,
  currentStep,
  maxNavigableStep,
  subtitle,
  title,
  watermark = "PLAN / 03",
  onStepSelect,
}: WizardShellProps) {
  const activeIndex = stepIndex(currentStep);
  const activeMeta = wizardMetaForStep(currentStep);
  const maxNavigableIndex = maxNavigableStep ? stepIndex(maxNavigableStep) : null;

  return (
    <main className={["page-shell", styles.wizardPage].join(" ")}>
      <div className={styles.wizardShell} data-watermark={watermark}>
        <nav className={styles.nav} aria-label="Plan journey">
          <a className={styles.navBrand} href="/">
            <span className={styles.navMenu} aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span>
              <strong>Floorplan</strong>
              <span>Protection plan</span>
            </span>
          </a>
          <div className={styles.navSteps} role="list">
            {wizardStepMeta.map((item) => {
              const isActive = item.id === currentStep;
              const isDisabled =
                maxNavigableIndex !== null && stepIndex(item.id) > maxNavigableIndex;
              const stepClass = [
                styles.navStep,
                styles.mono,
                isActive ? styles.navStepActive : "",
                isDisabled ? styles.navStepDisabled : "",
              ]
                .filter(Boolean)
                .join(" ");
              const stepContent = (
                <>
                  <span className={styles.navCode}>{item.code}</span>
                  <span className={styles.navLabel}>{item.label}</span>
                  <span className={styles.navMeta}>{item.meta}</span>
                </>
              );
              if (onStepSelect) {
                return (
                  <button
                    aria-current={isActive ? "step" : undefined}
                    aria-disabled={isDisabled || undefined}
                    className={stepClass}
                    data-testid={`wizard-nav-${item.id}`}
                    disabled={isDisabled}
                    key={item.id}
                    onClick={() => onStepSelect(item.id)}
                    role="listitem"
                    type="button"
                  >
                    {stepContent}
                  </button>
                );
              }
              return (
                <div aria-current={isActive ? "step" : undefined} className={stepClass} key={item.id} role="listitem">
                  {stepContent}
                </div>
              );
            })}
          </div>
        </nav>
        <div className={styles.sequenceBar} aria-hidden="true">
          {journeySteps.map((step, index) => (
            <span className={index <= activeIndex ? styles.sequenceBarActive : undefined} key={step.id} />
          ))}
        </div>
        <header className={styles.header}>
          <div>
            <div className={[styles.eyebrow, styles.mono].join(" ")}>
              {activeMeta.code} / {activeMeta.label}
            </div>
            <h1>{title}</h1>
            <p className={styles.muted}>{subtitle}</p>
          </div>
          <div className={styles.headerPlate} aria-hidden="true">
            <span className={styles.mono}>{activeMeta.meta}</span>
            <strong>{activeMeta.code}</strong>
          </div>
        </header>
        <div className={styles.body}>{children}</div>
      </div>
    </main>
  );
}
