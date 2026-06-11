"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui";
import type { VisualGuidanceItem, VisualGuidanceOpenedFrom } from "./manifest";
import styles from "./VisualGuidance.module.css";
import { useReducedMotion } from "./useReducedMotion";
import type { VisualGuidanceTrack } from "./useVisualGuidanceAnalytics";

type PlayerState = "loading" | "playing" | "paused" | "failed";

const FRAME_CONTROL_STYLE_ID = "floorplan2-svg-motion-control";

export function SvgMotionPlayer({
  item,
  openedFrom,
  trackEvent,
}: {
  item: VisualGuidanceItem;
  openedFrom: VisualGuidanceOpenedFrom;
  trackEvent?: VisualGuidanceTrack;
}) {
  const asset = item.asset.kind === "svg_motion" ? item.asset : null;
  const reducedMotion = useReducedMotion();
  const iframeRef = useRef<HTMLIFrameElement | null>(null);
  const loadStartedAtRef = useRef(now());
  const [playerState, setPlayerState] = useState<PlayerState>("loading");
  const [replayKey, setReplayKey] = useState(0);
  const [controlAvailable, setControlAvailable] = useState(true);

  useEffect(() => {
    loadStartedAtRef.current = now();
    setPlayerState("loading");
    setControlAvailable(true);
  }, [asset?.svgSrc, replayKey]);

  useEffect(() => {
    if (playerState !== "playing" && playerState !== "paused") return;
    const applied = applyFrameMotionRule(iframeRef.current, {
      paused: playerState === "paused",
      reducedMotion,
    });
    if (!applied) setControlAvailable(false);
  }, [playerState, reducedMotion, replayKey]);

  function handleLoad() {
    setPlayerState(reducedMotion ? "paused" : "playing");
    trackEvent?.("wizard_visual_asset_viewed", item, {
      openedFrom,
      reducedMotion,
      assetKind: reducedMotion ? "static_fallback" : "svg_motion",
      assetLoaded: true,
      assetLoadFailed: false,
      assetLoadMs: elapsedMs(loadStartedAtRef.current),
    });
  }

  function handleError() {
    setPlayerState("failed");
    trackEvent?.("wizard_visual_asset_viewed", item, {
      openedFrom,
      reducedMotion,
      assetKind: "svg_motion",
      assetLoaded: false,
      assetLoadFailed: true,
      assetLoadMs: elapsedMs(loadStartedAtRef.current),
    });
  }

  function pause() {
    setPlayerState("paused");
  }

  function play() {
    setPlayerState("playing");
  }

  function replay() {
    if (reducedMotion) return;
    setReplayKey((current) => current + 1);
  }

  const failed = playerState === "failed";
  const status = reducedMotion
    ? item.copy.reducedMotionLabel
    : failed
      ? item.copy.loadFailedLabel
      : playerState === "loading"
        ? item.copy.loadingLabel
        : playerState === "paused"
          ? `${item.copy.title} paused.`
          : `${item.copy.title} playing.`;

  return (
    <div className={styles.svgPlayer} data-reduced-motion={reducedMotion || undefined}>
      <div className={styles.svgStage}>
        {failed || !asset ? (
          <img
            alt={item.copy.posterAlt}
            className={styles.svgFallback}
            decoding="async"
            fetchPriority="low"
            loading="lazy"
            src={item.asset.posterSrc}
          />
        ) : (
          <iframe
            className={styles.svgFrame}
            key={replayKey}
            onError={handleError}
            onLoad={handleLoad}
            ref={iframeRef}
            src={asset.svgSrc}
            title={item.copy.posterAlt}
          />
        )}
      </div>

      <p className={styles.motionSummary}>{reducedMotion || failed ? item.copy.summary : item.copy.caption}</p>
      <p className={styles.motionStatus} aria-live="polite">
        {status}
      </p>

      {!reducedMotion && controlAvailable ? (
        <div className={styles.motionControls}>
          {playerState === "playing" ? (
            <Button type="button" variant="quiet" onClick={pause}>
              {item.copy.pauseLabel}
            </Button>
          ) : (
            <Button type="button" variant="quiet" onClick={play} disabled={playerState === "loading" || failed}>
              {playerState === "loading" ? item.copy.loadingLabel : item.copy.playLabel}
            </Button>
          )}
          <Button type="button" variant="quiet" onClick={replay} disabled={playerState === "loading" || failed}>
            {item.copy.replayLabel}
          </Button>
        </div>
      ) : null}
    </div>
  );
}

function applyFrameMotionRule(
  iframe: HTMLIFrameElement | null,
  options: { paused: boolean; reducedMotion: boolean },
): boolean {
  try {
    const frameDocument = iframe?.contentDocument;
    if (!frameDocument) return false;

    const existingStyle = frameDocument.getElementById(FRAME_CONTROL_STYLE_ID);
    const nextRule = options.reducedMotion
      ? "*, *::before, *::after { animation: none !important; transition: none !important; }"
      : options.paused
        ? "*, *::before, *::after { animation-play-state: paused !important; }"
        : "";

    if (!nextRule) {
      existingStyle?.remove();
      return true;
    }

    const style = existingStyle ?? frameDocument.createElement("style");
    style.id = FRAME_CONTROL_STYLE_ID;
    style.textContent = nextRule;
    if (!existingStyle) frameDocument.head.appendChild(style);
    return true;
  } catch {
    return false;
  }
}

function now(): number {
  return typeof performance === "undefined" ? Date.now() : performance.now();
}

function elapsedMs(startedAt: number): number {
  return Math.max(0, Math.round(now() - startedAt));
}
