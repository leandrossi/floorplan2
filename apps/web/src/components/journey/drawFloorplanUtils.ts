import type { MatrixPaintTool } from "./MatrixViewport";

export type DrawSubStep = 0 | 1 | 2;

export const DRAW_CELL_TYPES = [
  { value: -1, label: "Room", kind: "room" },
  { value: 1, label: "Wall", kind: "wall" },
  { value: 2, label: "Window", kind: "window" },
  { value: 3, label: "Door", kind: "door" },
  { value: 4, label: "Inside", kind: "interior" },
  { value: 0, label: "Outside", kind: "outdoor" },
] as const;

export const ROOM_PAINT_VALUE = -1;

export type MatrixCell = [number, number];

export function drawnStructKey(struct: number[][] | null): string {
  if (!struct?.length) return "";
  return JSON.stringify(struct);
}

export function countStructCells(struct: number[][] | null, value: number): number {
  if (!struct?.length) return 0;
  return struct.reduce((sum, row) => sum + row.filter((cell) => cell === value).length, 0);
}

export function hasMinimumDrawnContent(struct: number[][] | null): boolean {
  return countStructCells(struct, 4) > 0;
}

export function hasExteriorAdjacentDoor(struct: number[][] | null): boolean {
  if (!struct?.length) return false;
  const height = struct.length;
  const width = struct[0]?.length ?? 0;
  for (let row = 0; row < height; row += 1) {
    for (let col = 0; col < width; col += 1) {
      if (struct[row]?.[col] !== 3) continue;
      for (const [nextRow, nextCol] of [
        [row - 1, col],
        [row + 1, col],
        [row, col - 1],
        [row, col + 1],
      ]) {
        if (
          nextRow >= 0 &&
          nextRow < height &&
          nextCol >= 0 &&
          nextCol < width &&
          struct[nextRow]?.[nextCol] === 0
        ) {
          return true;
        }
      }
    }
  }
  return false;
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

export function drawSubStepCopy(step: DrawSubStep, paintTool: MatrixPaintTool): string {
  if (step === 0) return "Drag rectangles to draw whole rooms (walls + inside) at once";
  if (step === 1) return "Drag lines to add internal walls";
  return "Click or drag to adjust the plan";
}

export function drawSubStepDescription(step: DrawSubStep): string {
  if (step === 0) {
    return "Drag a rectangle for each room: the Room tool draws the wall outline and fills the inside in one go.";
  }
  if (step === 1) {
    return "Add internal walls between rooms when needed. You can skip this step if rooms are already separated.";
  }
  return "Place doors and windows at real proportions. Door width sets the scale for the whole home.";
}

export function drawSubStepGateMessage(step: DrawSubStep): string {
  if (step === 0) return "Paint at least one Inside cell to continue.";
  if (step === 2) return "Add at least one door touching Outside to continue.";
  return "";
}

export function isDrawStepReady(struct: number[][] | null, step: DrawSubStep): boolean {
  if (step === 0) return hasMinimumDrawnContent(struct);
  if (step === 2) return hasExteriorAdjacentDoor(struct);
  return true;
}

export function floorHasDrawnCanvas(floor: { latest_planner_run: { pipeline_version: string | null } | null }): boolean {
  return floor.latest_planner_run?.pipeline_version === "drawn";
}
