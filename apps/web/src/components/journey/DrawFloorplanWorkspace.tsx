"use client";

import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from "react";

import { api } from "@/lib/api";
import { assetUrl } from "@/lib/assetUrl";
import type { DrawnFloorplanGridResponse, ProjectFloor } from "@/lib/types";
import type { SalesActor } from "@/lib/salesAuth";
import { Button } from "@/components/ui/Button";
import {
  MatrixViewport,
  ROOM_PAINT_VALUE as MATRIX_ROOM_PAINT_VALUE,
  type MatrixCell,
  type MatrixPaintTool,
} from "./MatrixViewport";
import {
  DRAW_CELL_TYPES,
  type DrawSubStep,
  drawSubStepCopy,
  drawSubStepDescription,
  drawSubStepGateMessage,
  drawnStructKey,
  countStructCells,
  isDrawStepReady,
  roomCellOps,
} from "./drawFloorplanUtils";
import styles from "./Journey.module.css";

type ReviewBundle = {
  struct: number[][];
  rooms?: number[][];
  rooms_inferred?: number[][];
};

type DrawFloorplanWorkspaceProps = {
  projectId: string;
  floor: ProjectFloor;
  actor: SalesActor | null;
  entryContext: "self_serve" | "assisted_sales";
  onError: (message: string | null) => void;
  onFloorSaved: () => void | Promise<void>;
};

export type DrawFloorplanWorkspaceHandle = {
  flushSave: () => Promise<void>;
};

type ReviewSaveState = "idle" | "saving" | "saved" | "error";

function reviewSaveStateLabel(state: ReviewSaveState): string {
  if (state === "saving") return "Saving…";
  if (state === "saved") return "Saved";
  if (state === "error") return "Save failed";
  return "";
}

function messageFrom(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback;
}

export const DrawFloorplanWorkspace = forwardRef<DrawFloorplanWorkspaceHandle, DrawFloorplanWorkspaceProps>(
  function DrawFloorplanWorkspace({ projectId, floor, actor, entryContext, onError, onFloorSaved }, ref) {
    const [bundle, setBundle] = useState<ReviewBundle | null>(null);
    const [drawnStruct, setDrawnStruct] = useState<number[][] | null>(null);
    const [drawSubStep, setDrawSubStep] = useState<DrawSubStep>(0);
    const [paintTool, setPaintTool] = useState<MatrixPaintTool>("area");
    const [paintValue, setPaintValue] = useState(MATRIX_ROOM_PAINT_VALUE);
    const [scaleInfo, setScaleInfo] = useState<DrawnFloorplanGridResponse | null>(null);
    const [loading, setLoading] = useState(true);
    const [saveState, setSaveState] = useState<ReviewSaveState>("idle");
    const lastSavedDraftRef = useRef<string | null>(null);
    const autosaveSeqRef = useRef(0);
    const drawnStructRef = useRef<number[][] | null>(null);
    const pendingFlushRef = useRef<Promise<void> | null>(null);

    const access = { actor, entryContext };
    const interiorCellCount = countStructCells(drawnStruct, 4);
    const drawStepReady = isDrawStepReady(drawnStruct, drawSubStep);

    useEffect(() => {
      drawnStructRef.current = drawnStruct;
    }, [drawnStruct]);

    useEffect(() => {
      if (drawSubStep === 0) {
        setPaintTool("area");
        setPaintValue(MATRIX_ROOM_PAINT_VALUE);
        return;
      }
      if (drawSubStep === 1) {
        setPaintTool("line");
        setPaintValue(1);
        return;
      }
      setPaintTool("cell");
      setPaintValue(3);
    }, [drawSubStep]);

    useEffect(() => {
      let cancelled = false;
      setLoading(true);
      onError(null);

      async function loadBundle() {
        try {
          const review = await api.getFloorReview(projectId, floor.floor_id, access, "plan-validation");
          const bundleUrl = review.artifacts.review_bundle_url;
          if (!bundleUrl) throw new Error("Canvas bundle is not ready yet.");
          const response = await fetch(assetUrl(bundleUrl));
          if (!response.ok) throw new Error("Could not load the drawing canvas.");
          const nextBundle = (await response.json()) as ReviewBundle;
          if (cancelled) return;
          setBundle(nextBundle);
          const struct = nextBundle.struct.map((row) => [...row]);
          setDrawnStruct(struct);
          lastSavedDraftRef.current = drawnStructKey(struct);
        } catch (exc) {
          if (!cancelled) onError(messageFrom(exc, "Could not load the drawing canvas."));
        } finally {
          if (!cancelled) setLoading(false);
        }
      }

      void loadBundle();
      return () => {
        cancelled = true;
      };
    }, [floor.floor_id, projectId]);

    async function persistStruct(struct: number[][]): Promise<void> {
      const draftKey = drawnStructKey(struct);
      if (draftKey === lastSavedDraftRef.current) return;

      const requestSeq = autosaveSeqRef.current + 1;
      autosaveSeqRef.current = requestSeq;
      setSaveState("saving");

      try {
        const saved = await api.saveDrawnFloorplanGridForFloor(projectId, floor.floor_id, struct, access);
        if (autosaveSeqRef.current !== requestSeq) return;
        setScaleInfo(saved);
        lastSavedDraftRef.current = draftKey;
        setSaveState("saved");
        onError(null);
        await onFloorSaved();
      } catch (exc) {
        if (autosaveSeqRef.current !== requestSeq) return;
        setSaveState("error");
        onError(messageFrom(exc, "Could not save the drawn floorplan."));
        throw exc;
      }
    }

    async function flushSave(): Promise<void> {
      if (pendingFlushRef.current) {
        await pendingFlushRef.current;
        return;
      }
      const struct = drawnStructRef.current;
      if (!struct?.length) return;
      const task = persistStruct(struct);
      pendingFlushRef.current = task.finally(() => {
        pendingFlushRef.current = null;
      });
      await pendingFlushRef.current;
    }

    useImperativeHandle(ref, () => ({ flushSave }), [floor.floor_id]);

    useEffect(() => {
      if (!bundle || !drawnStruct?.length) return;

      const handle = window.setTimeout(() => {
        void persistStruct(drawnStruct).catch(() => undefined);
      }, 550);

      return () => window.clearTimeout(handle);
    }, [bundle, drawnStruct, floor.floor_id]);

    useEffect(() => {
      return () => {
        void flushSave();
      };
    }, [floor.floor_id]);

    function paintCells(cells: MatrixCell[], value: number) {
      const ops = value === MATRIX_ROOM_PAINT_VALUE ? roomCellOps(cells) : cells.map(([r, c]) => ({ r, c, v: value }));

      setDrawnStruct((current) => {
        const baseStruct = current ?? bundle?.struct;
        if (!baseStruct?.length) return current;
        const next = baseStruct.map((row) => [...row]);
        for (const { r, c, v } of ops) {
          if (next[r]?.[c] !== undefined) next[r][c] = v;
        }
        return next;
      });
    }

    if (loading) {
      return <p className={styles.muted}>Loading canvas for {floor.label}…</p>;
    }

    return (
      <div className={styles.drawSetupWorkspace}>
        <div className={styles.reviewVisualCard}>
          <div className={styles.reviewVisualHeader}>
            <span>Draw {floor.label}</span>
            <small>{drawSubStepCopy(drawSubStep, paintTool)}</small>
          </div>
          <MatrixViewport
            struct={drawnStruct}
            rooms={bundle?.rooms ?? null}
            roomsInferred={bundle?.rooms_inferred ?? null}
            validationCells={null}
            mode="paint"
            paintTool={paintTool}
            paintValue={paintValue}
            mainEntry={null}
            electricBoard={null}
            showRoomLayers
            ariaLabel={`Draw floorplan for ${floor.label}`}
            emptyLabel="Loading the drawing canvas..."
            onPick={() => undefined}
            onPaint={paintCells}
          />
        </div>

        <aside className={styles.drawSetupTools}>
          <div>
            <h3>Draw {floor.label} step by step</h3>
            <p className={styles.muted}>{drawSubStepDescription(drawSubStep)}</p>
          </div>

          <div className={styles.toolSection} aria-live="polite">
            <span className={styles.toolLabel}>Step {drawSubStep + 1} of 3</span>
            <div className={styles.segmented}>
              {(["Rooms", "Walls", "Doors"] as const).map((label, index) => (
                <button
                  className={drawSubStep === index ? styles.segmentedActive : ""}
                  key={label}
                  type="button"
                  aria-pressed={drawSubStep === index}
                  onClick={() => setDrawSubStep(index as DrawSubStep)}
                >
                  {label}
                </button>
              ))}
            </div>
            {!drawStepReady ? <small className={styles.muted}>{drawSubStepGateMessage(drawSubStep)}</small> : null}
          </div>

          <div className={styles.actions}>
            {drawSubStep < 2 ? (
              <Button
                type="button"
                onClick={() => setDrawSubStep((current) => (current + 1) as DrawSubStep)}
                disabled={!drawStepReady}
              >
                Next step
              </Button>
            ) : (
              <p className={styles.muted}>
                {floor.status === "source_configured"
                  ? "Drawing saved for this floor."
                  : "Paint at least one inside area to mark this floor as done."}
              </p>
            )}
          </div>

          <div className={styles.toolSection}>
            <span className={styles.toolLabel}>Adjustment size</span>
            <div className={styles.segmented}>
              {(["One point", "One line", "One area"] as const).map((label, index) => {
                const tool: MatrixPaintTool = index === 0 ? "cell" : index === 1 ? "line" : "area";
                return (
                  <button
                    key={label}
                    className={paintTool === tool ? styles.segmentedActive : ""}
                    type="button"
                    onClick={() => setPaintTool(tool)}
                  >
                    {label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className={styles.toolSection}>
            <span className={styles.toolLabel}>Mark as</span>
            <div className={styles.paintPalette}>
              {DRAW_CELL_TYPES.map((cellType) => (
                <button
                  className={paintValue === cellType.value ? styles.paintPaletteActive : ""}
                  data-cell={cellType.kind}
                  key={cellType.value}
                  type="button"
                  onClick={() => {
                    setPaintValue(cellType.value);
                    if (cellType.value === MATRIX_ROOM_PAINT_VALUE) setPaintTool("area");
                  }}
                >
                  <i />
                  {cellType.label}
                </button>
              ))}
            </div>
          </div>

          <div className={styles.correctionSummary}>
            <strong>{interiorCellCount}</strong>
            <span>{interiorCellCount === 1 ? "interior cell painted" : "interior cells painted"}</span>
            {scaleInfo ? (
              <small className={styles.muted}>
                Estimated size ~ {scaleInfo.estimated_width_m} m x {scaleInfo.estimated_height_m} m
              </small>
            ) : null}
            <small className={styles.reviewSaveState} data-state={saveState}>
              {reviewSaveStateLabel(saveState)}
            </small>
          </div>
        </aside>
      </div>
    );
  },
);
