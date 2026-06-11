"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui";
import type { VisualGuidanceItem, VisualGuidanceOpenedFrom } from "./manifest";
import styles from "./VisualGuidance.module.css";
import { useReducedMotion } from "./useReducedMotion";
import type { VisualGuidanceTrack } from "./useVisualGuidanceAnalytics";

export function GifLoopPanel({
  initiallyOpen = false,
  item,
  openedFrom,
  trackEvent,
  trackHelpOpenOnOpen = false,
}: {
  initiallyOpen?: boolean;
  item: VisualGuidanceItem;
  openedFrom: VisualGuidanceOpenedFrom;
  trackEvent?: VisualGuidanceTrack;
  trackHelpOpenOnOpen?: boolean;
}) {
  const reducedMotion = useReducedMotion();
  const [open, setOpen] = useState(initiallyOpen);
  const [loadFailed, setLoadFailed] = useState(false);
  const loadStartedAtRef = useRef<number | null>(null);
  const gifSrc = item.asset.kind === "gif_loop" ? item.asset.gifSrc : null;
  const shouldShowGif = open && !reducedMotion && gifSrc;

  useEffect(() => {
    setOpen(initiallyOpen);
  }, [initiallyOpen]);

  function openPanel() {
    setOpen(true);
    setLoadFailed(false);
    if (!reducedMotion) loadStartedAtRef.current = now();
    if (trackHelpOpenOnOpen) {
      trackEvent?.("wizard_help_opened", item, {
        openedFrom,
        reducedMotion,
      });
    }
    if (reducedMotion) {
      trackEvent?.("wizard_visual_asset_viewed", item, {
        openedFrom,
        reducedMotion: true,
        assetKind: "static_fallback",
        assetLoaded: true,
        assetLoadFailed: false,
      });
    }
  }

  function closePanel() {
    setOpen(false);
    setLoadFailed(false);
    loadStartedAtRef.current = null;
  }

  function trackLoaded(assetLoaded: boolean) {
    trackEvent?.("wizard_visual_asset_viewed", item, {
      openedFrom,
      reducedMotion: false,
      assetKind: "gif_loop",
      assetLoaded,
      assetLoadFailed: !assetLoaded,
      assetLoadMs: elapsedMs(loadStartedAtRef.current),
    });
  }

  return (
    <div className={styles.gifPanel} data-open={open || undefined}>
      <div className={styles.gifStage}>
        {shouldShowGif ? (
          <img
            alt=""
            decoding="async"
            fetchPriority="low"
            loading="lazy"
            onError={() => {
              setLoadFailed(true);
              trackLoaded(false);
            }}
            onLoad={() => trackLoaded(true)}
            src={gifSrc}
          />
        ) : (
          <img
            alt={item.copy.posterAlt}
            decoding="async"
            fetchPriority="low"
            loading="lazy"
            src={item.asset.posterSrc}
          />
        )}
      </div>

      <p className={styles.motionSummary}>
        {reducedMotion || loadFailed ? item.copy.summary : item.copy.caption}
      </p>
      <p className={styles.motionStatus} aria-live="polite">
        {reducedMotion ? item.copy.reducedMotionLabel : loadFailed ? item.copy.loadFailedLabel : item.copy.caption}
      </p>

      <div className={styles.motionControls}>
        {open ? (
          <Button type="button" variant="quiet" onClick={closePanel}>
            {item.copy.closeLabel}
          </Button>
        ) : (
          <Button type="button" variant="quiet" onClick={openPanel}>
            {item.copy.openLabel}
          </Button>
        )}
      </div>
    </div>
  );
}

function now(): number {
  return typeof performance === "undefined" ? Date.now() : performance.now();
}

function elapsedMs(startedAt: number | null): number {
  if (startedAt === null) return 0;
  return Math.max(0, Math.round(now() - startedAt));
}
