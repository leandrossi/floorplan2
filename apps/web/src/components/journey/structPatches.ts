import type { MatrixCell } from "./MatrixViewport";
import { ROOM_PAINT_VALUE } from "./MatrixViewport";

export type ReviewPatch = { r: number; c: number; v: number };

export function cellKey(row: number, col: number): string {
  return `${row}:${col}`;
}

export function normalizePatches(rawPatches: Array<Record<string, number>>): ReviewPatch[] {
  return rawPatches
    .map((patch) => ({
      r: Number(patch.r),
      c: Number(patch.c),
      v: Number(patch.v),
    }))
    .filter(
      (patch) =>
        Number.isInteger(patch.r) &&
        Number.isInteger(patch.c) &&
        Number.isInteger(patch.v) &&
        patch.r >= 0 &&
        patch.c >= 0 &&
        patch.v >= 0 &&
        patch.v <= 4,
    )
    .sort((left, right) => left.r - right.r || left.c - right.c);
}

export function applyPatchesToStruct(struct: number[][] | null, patches: ReviewPatch[]): number[][] | null {
  if (!struct?.length) return null;
  const next = struct.map((row) => [...row]);
  for (const patch of patches) {
    if (next[patch.r]?.[patch.c] !== undefined) {
      next[patch.r][patch.c] = patch.v;
    }
  }
  return next;
}

export function roomCellOps(cells: MatrixCell[]): Array<{ r: number; c: number; v: number }> {
  if (!cells.length) return [];
  let minRow = Infinity;
  let maxRow = -Infinity;
  let minCol = Infinity;
  let maxCol = -Infinity;
  for (const [row, col] of cells) {
    minRow = Math.min(minRow, row);
    maxRow = Math.max(maxRow, row);
    minCol = Math.min(minCol, col);
    maxCol = Math.max(maxCol, col);
  }
  return cells.map(([row, col]) => {
    const isBorder = row === minRow || row === maxRow || col === minCol || col === maxCol;
    return { r: row, c: col, v: isBorder ? 1 : 4 };
  });
}

export function applyPaintOps(
  baseStruct: number[][],
  patches: ReviewPatch[],
  cells: MatrixCell[],
  value: number,
): ReviewPatch[] {
  const ops = value === ROOM_PAINT_VALUE ? roomCellOps(cells) : cells.map(([r, c]) => ({ r, c, v: value }));
  const byCell = new Map(patches.map((patch) => [cellKey(patch.r, patch.c), patch]));
  for (const { r, c, v } of ops) {
    const originalValue = baseStruct[r]?.[c];
    if (originalValue === undefined) continue;
    const key = cellKey(r, c);
    if (originalValue === v) {
      byCell.delete(key);
    } else {
      byCell.set(key, { r, c, v });
    }
  }
  return Array.from(byCell.values()).sort((left, right) => left.r - right.r || left.c - right.c);
}

export function applyPaintToStruct(struct: number[][], cells: MatrixCell[], value: number): number[][] {
  const ops = value === ROOM_PAINT_VALUE ? roomCellOps(cells) : cells.map(([r, c]) => ({ r, c, v: value }));
  const next = struct.map((row) => [...row]);
  for (const { r, c, v } of ops) {
    if (next[r]?.[c] !== undefined) next[r][c] = v;
  }
  return next;
}
