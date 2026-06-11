"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui";
import type { EntryContext } from "@/lib/api";
import type { JourneyStep } from "@/lib/flow";
import {
  canonicalVisualGuidanceStep,
  getVisualGuidanceForStep,
  type VisualGuidanceOpenedFrom,
} from "./manifest";
import styles from "./VisualGuidance.module.css";
import { useReducedMotion } from "./useReducedMotion";
import { useVisualGuidanceAnalytics } from "./useVisualGuidanceAnalytics";
import { useVisualGuidanceLocale } from "./useVisualGuidanceLocale";
import { useVisualGuidanceSeen } from "./useVisualGuidanceSeen";
import { VisualGuidanceDrawer } from "./VisualGuidanceDrawer";
import { VisualGuidanceModal } from "./VisualGuidanceModal";

export function VisualGuidanceController({
  entryContext,
  projectId,
  step,
  trackEvent,
}: {
  entryContext: EntryContext;
  projectId: string;
  step: JourneyStep;
  trackEvent: (eventName: string, properties: Record<string, unknown>) => Promise<void>;
}) {
  const locale = useVisualGuidanceLocale();
  const reducedMotion = useReducedMotion();
  const [openedFrom, setOpenedFrom] = useState<VisualGuidanceOpenedFrom | null>(null);
  const autoOpenedKeyRef = useRef<string | null>(null);
  const item = useMemo(
    () => getVisualGuidanceForStep({ entryContext, locale, step }),
    [entryContext, locale, step],
  );
  const trackVisualGuidance = useVisualGuidanceAnalytics({
    entryContext,
    locale,
    projectId,
    trackEvent,
  });
  const { hydrated, markSeen, seen } = useVisualGuidanceSeen(projectId, step);
  const canonicalStep = canonicalVisualGuidanceStep(step);
  const controllerKey = `${projectId}:${canonicalStep}`;
  const shouldAutoOpen = entryContext === "self_serve" && canonicalStep !== "room-naming";

  useEffect(() => {
    setOpenedFrom(null);
  }, [controllerKey]);

  useEffect(() => {
    if (!item || !shouldAutoOpen || !hydrated || seen || openedFrom) return;
    if (autoOpenedKeyRef.current === controllerKey) return;

    autoOpenedKeyRef.current = controllerKey;
    setOpenedFrom("auto_modal");
    trackVisualGuidance("wizard_help_opened", item, {
      openedFrom: "auto_modal",
      reducedMotion,
    });
  }, [
    controllerKey,
    hydrated,
    item,
    openedFrom,
    reducedMotion,
    seen,
    shouldAutoOpen,
    trackVisualGuidance,
  ]);

  const openManual = useCallback(() => {
    if (!item) return;
    setOpenedFrom("manual_modal");
    trackVisualGuidance("wizard_help_opened", item, {
      openedFrom: "manual_modal",
      reducedMotion,
    });
  }, [item, reducedMotion, trackVisualGuidance]);

  const closeModal = useCallback(() => {
    markSeen();
    setOpenedFrom(null);
  }, [markSeen]);

  if (!item) return null;

  if (entryContext === "assisted_sales") {
    return <VisualGuidanceDrawer item={item} trackEvent={trackVisualGuidance} />;
  }

  return (
    <aside className={styles.guidanceLauncher} aria-label={item.copy.title}>
      <div className={styles.guidanceLauncherText}>
        <span className={styles.guidanceKicker}>Visual guide</span>
        <strong>{item.copy.title}</strong>
        <span>{item.copy.purpose}</span>
      </div>
      <Button type="button" variant="quiet" onClick={openManual}>
        {item.copy.openLabel}
      </Button>
      <VisualGuidanceModal
        item={item}
        onClose={closeModal}
        open={openedFrom !== null}
        openedFrom={openedFrom ?? "manual_modal"}
        trackEvent={trackVisualGuidance}
      />
    </aside>
  );
}
