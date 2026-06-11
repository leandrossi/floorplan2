import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GifLoopPanel } from "./GifLoopPanel";
import { MotionPlayer } from "./MotionPlayer";
import { SvgMotionPlayer } from "./SvgMotionPlayer";
import { VisualGuidanceModal } from "./VisualGuidanceModal";
import type { VisualGuidanceItem } from "./manifest";
import { useVisualGuidanceSeen, visualGuidanceSeenKey } from "./useVisualGuidanceSeen";

const copy = {
  title: "Upload quality",
  purpose: "Shows what makes a floorplan readable.",
  caption: "Use a complete, top-down plan.",
  summary: "Static fallback summary.",
  posterAlt: "Static upload quality poster.",
  openLabel: "View example",
  closeLabel: "Close example",
  playLabel: "Play example",
  pauseLabel: "Pause example",
  replayLabel: "Replay example",
  loadingLabel: "Loading visual example...",
  loadFailedLabel: "The visual could not load.",
  reducedMotionLabel: "Static example shown because reduced motion is enabled.",
  drawerLabel: "Open help",
};

const animationItem: VisualGuidanceItem = {
  assetId: "upload-quality-basics",
  step: "upload",
  entryContext: "self_serve",
  locale: "en",
  placement: "inline_card",
  asset: {
    kind: "in_product_animation",
    animationId: "upload_quality_compare",
    posterSrc: "/visual-guidance/upload-quality-poster.svg",
    posterFileSizeBytes: 2251,
    estimatedChunkBytesGzip: 0,
  },
  copy,
};

const gifItem: VisualGuidanceItem = {
  ...animationItem,
  assetId: "upload-retry-loop",
  asset: {
    kind: "gif_loop",
    posterSrc: "/visual-guidance/retry-poster.svg",
    posterFileSizeBytes: 512,
    gifSrc: "/visual-guidance/retry-loop.gif",
    gifFileSizeBytes: 8192,
  },
};

const svgItem: VisualGuidanceItem = {
  ...animationItem,
  assetId: "upload-floor-plan",
  placement: "modal",
  asset: {
    kind: "svg_motion",
    posterSrc: "/visual-guidance/motion/floor-plan-v1.svg",
    posterFileSizeBytes: 9667,
    svgSrc: "/visual-guidance/motion/floor-plan-v1.svg",
    svgFileSizeBytes: 9667,
  },
};

describe("visual guidance components", () => {
  beforeEach(() => {
    setReducedMotion(false);
    window.localStorage.clear();
  });

  it("uses static fallback and hides motion controls when reduced motion is enabled", async () => {
    setReducedMotion(true);
    const trackEvent = vi.fn();

    render(<MotionPlayer item={animationItem} openedFrom="inline_card" trackEvent={trackEvent} />);

    expect(await screen.findByText(copy.reducedMotionLabel)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: copy.playLabel })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: copy.replayLabel })).not.toBeInTheDocument();
    await waitFor(() =>
      expect(trackEvent).toHaveBeenCalledWith(
        "wizard_visual_asset_viewed",
        animationItem,
        expect.objectContaining({
          assetKind: "static_fallback",
          assetLoaded: true,
          reducedMotion: true,
        }),
      ),
    );
  });

  it("does not set a GIF src until the loop panel is explicitly opened", () => {
    const { container } = render(<GifLoopPanel item={gifItem} openedFrom="inline_card" />);

    expect(container.querySelector('img[src="/visual-guidance/retry-loop.gif"]')).toBeNull();
    expect(container.querySelector('img[src="/visual-guidance/retry-poster.svg"]')).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: copy.openLabel }));

    expect(container.querySelector('img[src="/visual-guidance/retry-loop.gif"]')).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: copy.pauseLabel })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: copy.replayLabel })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: copy.closeLabel }));
    expect(container.querySelector('img[src="/visual-guidance/retry-loop.gif"]')).toBeNull();
  });

  it("loads SVG motion assets through an iframe and tracks the load", () => {
    const trackEvent = vi.fn();

    render(<SvgMotionPlayer item={svgItem} openedFrom="auto_modal" trackEvent={trackEvent} />);

    const frame = screen.getByTitle(copy.posterAlt);
    expect(frame).toHaveAttribute("src", "/visual-guidance/motion/floor-plan-v1.svg");

    fireEvent.load(frame);

    expect(trackEvent).toHaveBeenCalledWith(
      "wizard_visual_asset_viewed",
      svgItem,
      expect.objectContaining({
        assetKind: "svg_motion",
        assetLoaded: true,
        assetLoadFailed: false,
        openedFrom: "auto_modal",
        reducedMotion: false,
      }),
    );
  });

  it("persists visual guidance dismissal by project and canonical step", async () => {
    render(<SeenProbe projectId="project-1" step="electric-board" />);

    expect(await screen.findByTestId("seen-state")).toHaveTextContent("unseen");
    fireEvent.click(screen.getByRole("button", { name: "Mark seen" }));

    const key = visualGuidanceSeenKey("project-1", "alarm-panel-location");
    expect(window.localStorage.getItem(key)).toBe("true");
    expect(screen.getByTestId("seen-state")).toHaveTextContent("seen");
  });

  it("closes the modal with Escape and restores focus", async () => {
    const onClose = vi.fn();

    render(<ModalHarness onClose={onClose} />);

    const origin = screen.getByRole("button", { name: "Origin" });
    origin.focus();
    fireEvent.click(origin);

    await waitFor(() => expect(screen.getByRole("button", { name: copy.closeLabel })).toHaveFocus());

    fireEvent.keyDown(document, { key: "Escape" });

    expect(onClose).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(origin).toHaveFocus());
  });
});

function ModalHarness({ onClose }: { onClose: () => void }) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        Origin
      </button>
      <VisualGuidanceModal
        item={svgItem}
        onClose={() => {
          setOpen(false);
          onClose();
        }}
        open={open}
        openedFrom="manual_modal"
        trackEvent={vi.fn()}
      />
    </>
  );
}

function SeenProbe({ projectId, step }: { projectId: string; step: "electric-board" }) {
  const { hydrated, markSeen, seen } = useVisualGuidanceSeen(projectId, step);

  return (
    <div>
      <span data-testid="seen-state">{hydrated ? (seen ? "seen" : "unseen") : "loading"}</span>
      <button type="button" onClick={markSeen}>
        Mark seen
      </button>
    </div>
  );
}

function setReducedMotion(matches: boolean) {
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches,
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  });
}
