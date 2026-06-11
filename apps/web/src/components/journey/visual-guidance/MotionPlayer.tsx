"use client";

import type { ComponentType } from "react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui";
import type { VisualGuidanceAnimationId, VisualGuidanceItem, VisualGuidanceOpenedFrom } from "./manifest";
import styles from "./VisualGuidance.module.css";
import { useReducedMotion } from "./useReducedMotion";
import type { VisualGuidanceTrack } from "./useVisualGuidanceAnalytics";

type AnimationComponent = ComponentType<{ isPlaying: boolean; replayKey: number }>;

const animationLoaders: Record<VisualGuidanceAnimationId, () => Promise<{ default: AnimationComponent }>> = {
  upload_quality_compare: () => import("./animations/UploadQualityAnimation"),
};

type PlayerState = "poster" | "playing" | "paused";

export function MotionPlayer({
  item,
  openedFrom,
  trackEvent,
}: {
  item: VisualGuidanceItem;
  openedFrom: VisualGuidanceOpenedFrom;
  trackEvent?: VisualGuidanceTrack;
}) {
  const reducedMotion = useReducedMotion();
  const [playerState, setPlayerState] = useState<PlayerState>("poster");
  const [Animation, setAnimation] = useState<AnimationComponent | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);
  const [replayKey, setReplayKey] = useState(0);
  const reducedMotionTrackedRef = useRef(false);
  const loadStartedAtRef = useRef<number | null>(null);
  const status =
    reducedMotion
      ? item.copy.reducedMotionLabel
      : loadFailed
        ? item.copy.loadFailedLabel
        : loading
          ? item.copy.loadingLabel
          : playerState === "playing"
            ? `${item.copy.title} playing.`
            : playerState === "paused"
              ? `${item.copy.title} paused.`
              : item.copy.caption;

  useEffect(() => {
    if (!reducedMotion) return;
    setPlayerState("poster");
    if (reducedMotionTrackedRef.current) return;
    reducedMotionTrackedRef.current = true;
    trackEvent?.("wizard_visual_asset_viewed", item, {
      openedFrom,
      reducedMotion: true,
      assetKind: "static_fallback",
      assetLoaded: true,
      assetLoadFailed: false,
    });
  }, [item, openedFrom, reducedMotion, trackEvent]);

  useEffect(() => {
    if (item.asset.kind !== "in_product_animation") return;
    if (reducedMotion || playerState === "poster" || Animation || loading || loadFailed) return;

    let cancelled = false;
    setLoading(true);
    loadStartedAtRef.current = now();

    animationLoaders[item.asset.animationId]()
      .then((module) => {
        if (cancelled) return;
        setAnimation(() => module.default);
        setLoading(false);
        trackEvent?.("wizard_visual_asset_viewed", item, {
          openedFrom,
          reducedMotion: false,
          assetKind: "in_product_animation",
          assetLoaded: true,
          assetLoadFailed: false,
          assetLoadMs: elapsedMs(loadStartedAtRef.current),
        });
      })
      .catch(() => {
        if (cancelled) return;
        setLoadFailed(true);
        setLoading(false);
        setPlayerState("poster");
        trackEvent?.("wizard_visual_asset_viewed", item, {
          openedFrom,
          reducedMotion: false,
          assetKind: "in_product_animation",
          assetLoaded: false,
          assetLoadFailed: true,
          assetLoadMs: elapsedMs(loadStartedAtRef.current),
        });
      });

    return () => {
      cancelled = true;
    };
  }, [Animation, item, loadFailed, loading, openedFrom, playerState, reducedMotion, trackEvent]);

  function play() {
    if (reducedMotion) return;
    setPlayerState("playing");
  }

  function pause() {
    setPlayerState("paused");
  }

  function replay() {
    if (reducedMotion) return;
    setReplayKey((current) => current + 1);
    setPlayerState("playing");
  }

  const showAnimation = !reducedMotion && Animation && playerState !== "poster" && !loadFailed;

  return (
    <div className={styles.motionPlayer} data-reduced-motion={reducedMotion || undefined}>
      <div className={styles.motionStage}>
        {showAnimation ? (
          <Animation isPlaying={playerState === "playing"} replayKey={replayKey} />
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

      <p className={styles.motionSummary}>{reducedMotion || loadFailed ? item.copy.summary : item.copy.caption}</p>

      <p className={styles.motionStatus} aria-live="polite">
        {status}
      </p>

      {!reducedMotion ? (
        <div className={styles.motionControls}>
          {playerState === "playing" ? (
            <Button type="button" variant="quiet" onClick={pause}>
              {item.copy.pauseLabel}
            </Button>
          ) : (
            <Button type="button" variant="quiet" onClick={play} disabled={loading}>
              {loading ? item.copy.loadingLabel : item.copy.playLabel}
            </Button>
          )}
          <Button type="button" variant="quiet" onClick={replay} disabled={loading}>
            {item.copy.replayLabel}
          </Button>
        </div>
      ) : null}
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
