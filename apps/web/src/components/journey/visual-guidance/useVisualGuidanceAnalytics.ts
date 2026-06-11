"use client";

import { useCallback } from "react";
import type { EntryContext } from "@/lib/api";
import type {
  VisualGuidanceAssetKind,
  VisualGuidanceItem,
  VisualGuidanceLocale,
  VisualGuidanceOpenedFrom,
} from "./manifest";

export type VisualGuidanceEventName = "wizard_help_opened" | "wizard_visual_asset_viewed";

export type VisualGuidanceEventDetails = {
  openedFrom: VisualGuidanceOpenedFrom;
  reducedMotion: boolean;
  assetKind?: VisualGuidanceAssetKind;
  assetLoaded?: boolean;
  assetLoadMs?: number;
  assetLoadFailed?: boolean;
};

export type VisualGuidanceTrack = (
  eventName: VisualGuidanceEventName,
  item: VisualGuidanceItem,
  details: VisualGuidanceEventDetails,
) => void;

export function useVisualGuidanceAnalytics({
  entryContext,
  locale,
  projectId,
  trackEvent,
}: {
  entryContext: EntryContext;
  locale: VisualGuidanceLocale;
  projectId: string;
  trackEvent: (eventName: string, properties: Record<string, unknown>) => Promise<void>;
}): VisualGuidanceTrack {
  return useCallback(
    (eventName, item, details) => {
      void trackEvent(eventName, {
        entry_context: entryContext,
        project_id: projectId,
        step: item.step,
        asset_id: item.assetId,
        asset_kind: details.assetKind ?? item.asset.kind,
        locale,
        opened_from: details.openedFrom,
        reduced_motion: details.reducedMotion,
        ...(typeof details.assetLoaded === "boolean" ? { asset_loaded: details.assetLoaded } : {}),
        ...(typeof details.assetLoadMs === "number" ? { asset_load_ms: details.assetLoadMs } : {}),
        ...(typeof details.assetLoadFailed === "boolean"
          ? { asset_load_failed: details.assetLoadFailed }
          : {}),
      });
    },
    [entryContext, locale, projectId, trackEvent],
  );
}
