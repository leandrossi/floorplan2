"use client";

import { useEffect, useMemo, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { AdminOrderMatrix, AdminOrderMatrixCorrectResponse, UUID } from "@/lib/types";
import { Alert, Button } from "@/components/ui";
import { MatrixViewport, ROOM_PAINT_VALUE } from "@/components/journey/MatrixViewport";
import type { MatrixCell, MatrixPaintTool } from "@/components/journey/MatrixViewport";
import {
  applyPaintOps,
  applyPaintToStruct,
  applyPatchesToStruct,
  normalizePatches,
  type ReviewPatch,
} from "@/components/journey/structPatches";
import { AdminModal } from "./AdminModal";
import styles from "./Admin.module.css";

const PAINT_TOOLS = [
  { value: 1, label: "Wall" },
  { value: 2, label: "Window" },
  { value: 3, label: "Door" },
  { value: 4, label: "Inside" },
  { value: 0, label: "Outside" },
] as const;

type AdminMatrixEditorProps = {
  adminToken: string;
  orderId: UUID;
  onClose: () => void;
  onSaved: (response: AdminOrderMatrixCorrectResponse) => void;
};

export function AdminMatrixEditor({ adminToken, orderId, onClose, onSaved }: AdminMatrixEditorProps) {
  const [matrix, setMatrix] = useState<AdminOrderMatrix | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [validation, setValidation] = useState<Record<string, unknown> | null>(null);
  const [patches, setPatches] = useState<ReviewPatch[]>([]);
  const [drawnStruct, setDrawnStruct] = useState<number[][] | null>(null);
  const [paintValue, setPaintValue] = useState(1);
  const [paintTool, setPaintTool] = useState<MatrixPaintTool>("cell");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .getAdminOrderMatrix(adminToken, orderId)
      .then((payload) => {
        if (cancelled) return;
        setMatrix(payload);
        setPatches(normalizePatches(payload.struct_patch_json));
        setDrawnStruct(payload.pipeline === "drawn" ? payload.struct.map((row) => [...row]) : null);
      })
      .catch((exc) => {
        if (cancelled) return;
        setError(messageFrom(exc, "Could not load the matrix for editing."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [adminToken, orderId]);

  const baseStruct = matrix?.struct ?? null;
  const isDrawn = matrix?.pipeline === "drawn";
  const effectiveStruct = useMemo(() => {
    if (isDrawn) return drawnStruct;
    return applyPatchesToStruct(baseStruct, patches);
  }, [baseStruct, drawnStruct, isDrawn, patches]);

  const validationCells = useMemo(() => {
    if (!validation || typeof validation !== "object") return null;
    const errorCells = Array.isArray(validation.error_cells) ? validation.error_cells : [];
    return {
      error: errorCells.filter((cell): cell is MatrixCell => {
        return Array.isArray(cell) && cell.length >= 2 && typeof cell[0] === "number" && typeof cell[1] === "number";
      }),
    };
  }, [validation]);

  function paintCells(cells: MatrixCell[], value: number) {
    if (isDrawn) {
      setDrawnStruct((current) => {
        const base = current ?? baseStruct;
        if (!base?.length) return current;
        return applyPaintToStruct(base, cells, value);
      });
      return;
    }
    if (!baseStruct?.length) return;
    setPatches((current) => applyPaintOps(baseStruct, current, cells, value));
  }

  async function save() {
    if (!matrix) return;
    setBusy(true);
    setError(null);
    setValidation(null);
    try {
      const response = await api.correctAdminOrderMatrix(adminToken, orderId, {
        pipeline: matrix.pipeline,
        struct_patch_json: isDrawn ? undefined : patches.map((patch) => ({ r: patch.r, c: patch.c, v: patch.v })),
        struct: isDrawn ? drawnStruct ?? undefined : undefined,
      });
      onSaved(response);
      onClose();
    } catch (exc) {
      const payload = parseApiError(exc);
      setValidation(payload?.validation ?? null);
      setError(payload?.message ?? messageFrom(exc, "Could not save the matrix correction."));
    } finally {
      setBusy(false);
    }
  }

  const canEdit = matrix?.can_edit ?? false;

  return (
    <AdminModal
      footer={
        <div className={styles.modalActions}>
          <Button disabled={busy} onClick={onClose} type="button" variant="secondary">
            Cancel
          </Button>
          <Button disabled={busy || !canEdit || loading || !effectiveStruct} onClick={save} type="button">
            {busy ? "Saving and recalculating..." : "Save and recalculate"}
          </Button>
        </div>
      }
      onClose={onClose}
      title="Correct generated matrix"
    >
      {loading ? <p className={styles.muted}>Loading matrix...</p> : null}
      {error ? <Alert tone="danger">{error}</Alert> : null}
      {!loading && matrix && !matrix.can_edit ? (
        <Alert tone="info">{matrix.edit_blocked_reason ?? "Matrix edits are blocked for this order."}</Alert>
      ) : null}
      {!loading && matrix?.can_edit ? (
        <Alert tone="info">
          Saving regenerates the risk plan, device plan, and recalculates the kit price. Payment differences are reconciled
          offline.
        </Alert>
      ) : null}
      {effectiveStruct ? (
        <>
          <div className={styles.matrixToolRow}>
            {PAINT_TOOLS.map((tool) => (
              <button
                className={paintValue === tool.value ? styles.segmentedActive : styles.segmentedButton}
                key={tool.label}
                onClick={() => setPaintValue(tool.value)}
                type="button"
              >
                {tool.label}
              </button>
            ))}
            {isDrawn ? (
              <button
                className={paintValue === ROOM_PAINT_VALUE ? styles.segmentedActive : styles.segmentedButton}
                onClick={() => {
                  setPaintValue(ROOM_PAINT_VALUE);
                  setPaintTool("area");
                }}
                type="button"
              >
                Room
              </button>
            ) : null}
            <label className={styles.matrixToolSelect}>
              Tool
              <select onChange={(event) => setPaintTool(event.target.value as MatrixPaintTool)} value={paintTool}>
                <option value="cell">Cell</option>
                <option value="line">Line</option>
                <option value="area">Area</option>
              </select>
            </label>
          </div>
          <MatrixViewport
            ariaLabel="Admin matrix editor"
            mode={canEdit ? "paint" : "view"}
            onPaint={paintCells}
            paintTool={paintTool}
            paintValue={paintValue}
            rooms={matrix?.rooms ?? null}
            roomsInferred={matrix?.rooms_inferred ?? null}
            struct={effectiveStruct}
            validationCells={validationCells}
          />
        </>
      ) : null}
    </AdminModal>
  );
}

function messageFrom(exc: unknown, fallback: string): string {
  return exc instanceof Error ? exc.message : fallback;
}

function parseApiError(exc: unknown): { message?: string; validation?: Record<string, unknown> } | null {
  if (!(exc instanceof ApiError)) return null;
  const detail = exc.detail;
  if (typeof detail === "string") return { message: detail };
  if (detail && typeof detail === "object") {
    const payload = detail as { message?: string; validation?: Record<string, unknown> };
    return { message: payload.message ?? exc.message, validation: payload.validation };
  }
  return { message: exc.message };
}
