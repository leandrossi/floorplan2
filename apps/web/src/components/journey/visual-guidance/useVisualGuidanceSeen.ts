"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { JourneyStep } from "@/lib/flow";
import { canonicalVisualGuidanceStep } from "./manifest";

const STORAGE_PREFIX = "floorplan2.visualGuidance.dismissed";
const memorySeen = new Set<string>();

export function visualGuidanceSeenKey(projectId: string, step: JourneyStep): string {
  return `${STORAGE_PREFIX}:${projectId}:${canonicalVisualGuidanceStep(step)}`;
}

export function useVisualGuidanceSeen(projectId: string, step: JourneyStep) {
  const key = useMemo(() => visualGuidanceSeenKey(projectId, step), [projectId, step]);
  const [hydrated, setHydrated] = useState(false);
  const [seen, setSeen] = useState(false);

  useEffect(() => {
    setHydrated(false);
    setSeen(false);

    let nextSeen = false;
    try {
      nextSeen = window.localStorage.getItem(key) === "true";
    } catch {
      nextSeen = memorySeen.has(key);
    }

    setSeen(nextSeen);
    setHydrated(true);
  }, [key]);

  const markSeen = useCallback(() => {
    memorySeen.add(key);
    setSeen(true);
    try {
      window.localStorage.setItem(key, "true");
    } catch {
      // Memory fallback already recorded the dismissal.
    }
  }, [key]);

  const resetSeenForTests = useCallback(() => {
    memorySeen.delete(key);
    setSeen(false);
    try {
      window.localStorage.removeItem(key);
    } catch {
      // Tests and private browsing can run without storage.
    }
  }, [key]);

  return { hydrated, seen, markSeen, resetSeenForTests };
}
