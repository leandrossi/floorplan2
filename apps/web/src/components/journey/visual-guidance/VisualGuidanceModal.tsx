"use client";

import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { GifLoopPanel } from "./GifLoopPanel";
import type { VisualGuidanceItem, VisualGuidanceOpenedFrom } from "./manifest";
import { MotionPlayer } from "./MotionPlayer";
import { SvgMotionPlayer } from "./SvgMotionPlayer";
import styles from "./VisualGuidance.module.css";
import type { VisualGuidanceTrack } from "./useVisualGuidanceAnalytics";

export function VisualGuidanceModal({
  item,
  onClose,
  open,
  openedFrom,
  trackEvent,
}: {
  item: VisualGuidanceItem;
  onClose: () => void;
  open: boolean;
  openedFrom: VisualGuidanceOpenedFrom;
  trackEvent?: VisualGuidanceTrack;
}) {
  const titleId = useId();
  const descriptionId = useId();
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const panelRef = useRef<HTMLElement | null>(null);
  const overlayRef = useRef<HTMLDivElement | null>(null);
  const previousActiveElementRef = useRef<Element | null>(null);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!open) return;

    previousActiveElementRef.current = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const restoreInert = applyBackgroundInert(overlayRef.current);
    window.setTimeout(() => closeButtonRef.current?.focus(), 0);

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
        return;
      }

      if (event.key === "Tab") {
        trapFocus(event, panelRef.current);
      }
    }

    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = previousOverflow;
      restoreInert();
      const previousActiveElement = previousActiveElementRef.current;
      if (previousActiveElement instanceof HTMLElement) previousActiveElement.focus();
    };
  }, [onClose, open]);

  if (!mounted || !open) return null;

  return createPortal(
    <div
      className={styles.modalOverlay}
      data-visual-guidance-portal="true"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      ref={overlayRef}
      role="presentation"
    >
      <section
        aria-describedby={descriptionId}
        aria-labelledby={titleId}
        aria-modal="true"
        className={styles.modalPanel}
        ref={panelRef}
        role="dialog"
        tabIndex={-1}
      >
        <header className={styles.modalHeader}>
          <div className={styles.modalHeaderText}>
            <span className={styles.guidanceKicker}>Visual guide</span>
            <h2 id={titleId} tabIndex={-1}>
              {item.copy.title}
            </h2>
            <p id={descriptionId}>{item.copy.purpose}</p>
          </div>
          <button
            aria-label={item.copy.closeLabel}
            className={styles.modalClose}
            onClick={onClose}
            ref={closeButtonRef}
            type="button"
          >
            {item.copy.closeLabel}
          </button>
        </header>
        <div className={styles.modalBody}>{renderModalPlayer(item, openedFrom, trackEvent)}</div>
      </section>
    </div>,
    document.body,
  );
}

function renderModalPlayer(
  item: VisualGuidanceItem,
  openedFrom: VisualGuidanceOpenedFrom,
  trackEvent?: VisualGuidanceTrack,
) {
  if (item.asset.kind === "svg_motion") {
    return <SvgMotionPlayer item={item} openedFrom={openedFrom} trackEvent={trackEvent} />;
  }

  if (item.asset.kind === "gif_loop") {
    return <GifLoopPanel initiallyOpen item={item} openedFrom={openedFrom} trackEvent={trackEvent} />;
  }

  if (item.asset.kind === "static_fallback") {
    return (
      <figure className={styles.posterFigure}>
        <img
          alt={item.copy.posterAlt}
          decoding="async"
          fetchPriority="low"
          loading="lazy"
          src={item.asset.posterSrc}
        />
        <figcaption>{item.copy.summary}</figcaption>
      </figure>
    );
  }

  return <MotionPlayer item={item} openedFrom={openedFrom} trackEvent={trackEvent} />;
}

function applyBackgroundInert(overlay: HTMLElement | null): () => void {
  if (!overlay || !("inert" in HTMLElement.prototype)) return () => {};

  const siblings = Array.from(document.body.children).filter((child): child is HTMLElement => {
    return child instanceof HTMLElement && child !== overlay;
  });
  const previousValues = siblings.map((element) => ({
    element,
    inert: (element as HTMLElement & { inert: boolean }).inert,
  }));

  for (const sibling of siblings) {
    (sibling as HTMLElement & { inert: boolean }).inert = true;
  }

  return () => {
    for (const previous of previousValues) {
      (previous.element as HTMLElement & { inert: boolean }).inert = previous.inert;
    }
  };
}

function trapFocus(event: KeyboardEvent, panel: HTMLElement | null) {
  if (!panel) return;

  const focusable = getFocusableElements(panel);
  if (!focusable.length) {
    event.preventDefault();
    panel.focus();
    return;
  }

  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  const activeElement = document.activeElement;

  if (event.shiftKey && activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

function getFocusableElements(root: HTMLElement): HTMLElement[] {
  return Array.from(
    root.querySelectorAll<HTMLElement>(
      [
        "a[href]",
        "button:not([disabled])",
        "textarea:not([disabled])",
        "input:not([disabled])",
        "select:not([disabled])",
        "iframe",
        "[tabindex]:not([tabindex='-1'])",
      ].join(","),
    ),
  ).filter((element) => !element.hasAttribute("disabled") && element.getAttribute("aria-hidden") !== "true");
}
