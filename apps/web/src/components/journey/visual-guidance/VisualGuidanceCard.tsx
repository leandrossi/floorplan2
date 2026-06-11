"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui";
import type { VisualGuidanceItem } from "./manifest";
import { GifLoopPanel } from "./GifLoopPanel";
import { MotionPlayer } from "./MotionPlayer";
import { SvgMotionPlayer } from "./SvgMotionPlayer";
import styles from "./VisualGuidance.module.css";
import { useReducedMotion } from "./useReducedMotion";
import type { VisualGuidanceTrack } from "./useVisualGuidanceAnalytics";

export function VisualGuidanceCard({
  item,
  trackEvent,
}: {
  item: VisualGuidanceItem;
  trackEvent?: VisualGuidanceTrack;
}) {
  const reducedMotion = useReducedMotion();
  const [expanded, setExpanded] = useState(false);
  const posterStartedAtRef = useRef(now());
  const posterTrackedRef = useRef(false);

  function trackPoster(assetLoaded: boolean) {
    if (posterTrackedRef.current) return;
    posterTrackedRef.current = true;
    trackEvent?.("wizard_visual_asset_viewed", item, {
      openedFrom: "inline_card",
      reducedMotion,
      assetKind: "static_fallback",
      assetLoaded,
      assetLoadFailed: !assetLoaded,
      assetLoadMs: elapsedMs(posterStartedAtRef.current),
    });
  }

  function openExample() {
    setExpanded(true);
    trackEvent?.("wizard_help_opened", item, {
      openedFrom: "inline_card",
      reducedMotion,
    });
  }

  function closeExample() {
    setExpanded(false);
  }

  return (
    <section className={styles.guidanceCard} aria-label={item.copy.title}>
      <div className={styles.guidanceIntro}>
        <span className={styles.guidanceKicker}>Visual guide</span>
        <h3>{item.copy.title}</h3>
        <p>{item.copy.purpose}</p>
      </div>

      {!expanded ? (
        <>
          <figure className={styles.posterFigure}>
            <img
              alt={item.copy.posterAlt}
              decoding="async"
              fetchPriority="low"
              loading="lazy"
              onError={() => trackPoster(false)}
              onLoad={() => trackPoster(true)}
              src={item.asset.posterSrc}
            />
            <figcaption>{item.copy.caption}</figcaption>
          </figure>
          <div className={styles.guidanceActions}>
            <Button type="button" variant="quiet" onClick={openExample}>
              {item.copy.openLabel}
            </Button>
          </div>
        </>
      ) : (
        <div className={styles.expandedGuidance}>
          {item.asset.kind === "gif_loop" ? (
            <GifLoopPanel initiallyOpen item={item} openedFrom="inline_card" trackEvent={trackEvent} />
          ) : item.asset.kind === "svg_motion" ? (
            <SvgMotionPlayer item={item} openedFrom="inline_card" trackEvent={trackEvent} />
          ) : (
            <MotionPlayer item={item} openedFrom="inline_card" trackEvent={trackEvent} />
          )}
          <div className={styles.guidanceActions}>
            <Button type="button" variant="quiet" onClick={closeExample}>
              {item.copy.closeLabel}
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}

function now(): number {
  return typeof performance === "undefined" ? Date.now() : performance.now();
}

function elapsedMs(startedAt: number): number {
  return Math.max(0, Math.round(now() - startedAt));
}
