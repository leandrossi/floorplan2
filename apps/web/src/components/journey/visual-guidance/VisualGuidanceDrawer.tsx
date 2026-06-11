"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui";
import type { VisualGuidanceItem } from "./manifest";
import { GifLoopPanel } from "./GifLoopPanel";
import { MotionPlayer } from "./MotionPlayer";
import { SvgMotionPlayer } from "./SvgMotionPlayer";
import styles from "./VisualGuidance.module.css";
import { useReducedMotion } from "./useReducedMotion";
import type { VisualGuidanceTrack } from "./useVisualGuidanceAnalytics";

export function VisualGuidanceDrawer({
  item,
  trackEvent,
}: {
  item: VisualGuidanceItem;
  trackEvent?: VisualGuidanceTrack;
}) {
  const panelId = useId();
  const reducedMotion = useReducedMotion();
  const [open, setOpen] = useState(false);

  function toggleOpen() {
    const nextOpen = !open;
    setOpen(nextOpen);
    if (nextOpen) {
      trackEvent?.("wizard_help_opened", item, {
        openedFrom: "drawer",
        reducedMotion,
      });
    }
  }

  return (
    <aside className={styles.guidanceDrawer}>
      <Button
        aria-controls={panelId}
        aria-expanded={open}
        type="button"
        variant="quiet"
        onClick={toggleOpen}
      >
        {open ? item.copy.closeLabel : item.copy.drawerLabel}
      </Button>

      {open ? (
        <div className={styles.drawerPanel} id={panelId} role="region" aria-label={item.copy.title}>
          <div className={styles.guidanceIntro}>
            <span className={styles.guidanceKicker}>Visual guide</span>
            <h3>{item.copy.title}</h3>
            <p>{item.copy.summary}</p>
          </div>
          {item.asset.kind === "gif_loop" ? (
            <GifLoopPanel initiallyOpen item={item} openedFrom="drawer" trackEvent={trackEvent} />
          ) : item.asset.kind === "svg_motion" ? (
            <SvgMotionPlayer item={item} openedFrom="drawer" trackEvent={trackEvent} />
          ) : (
            <MotionPlayer item={item} openedFrom="drawer" trackEvent={trackEvent} />
          )}
        </div>
      ) : null}
    </aside>
  );
}
