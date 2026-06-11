"use client";

import { useEffect, useState } from "react";
import type { VisualGuidanceLocale } from "./manifest";

export function resolveVisualGuidanceLocale(): VisualGuidanceLocale {
  if (typeof document !== "undefined") {
    const lang = document.documentElement.lang.toLowerCase();
    if (lang.startsWith("es")) return "es";
  }

  if (typeof navigator !== "undefined") {
    const lang = navigator.language.toLowerCase();
    if (lang.startsWith("es")) return "es";
  }

  return "en";
}

export function useVisualGuidanceLocale(): VisualGuidanceLocale {
  const [locale, setLocale] = useState<VisualGuidanceLocale>("en");

  useEffect(() => {
    setLocale(resolveVisualGuidanceLocale());
  }, []);

  return locale;
}
