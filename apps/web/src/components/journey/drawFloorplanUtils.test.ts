import { describe, expect, it } from "vitest";
import {
  countStructCells,
  floorHasDrawnCanvas,
  hasMinimumDrawnContent,
  isDrawStepReady,
} from "./drawFloorplanUtils";

describe("drawFloorplanUtils", () => {
  const blankStruct = [
    [0, 0, 0],
    [0, 0, 0],
    [0, 0, 0],
  ];
  const drawnStruct = [
    [0, 0, 0],
    [0, 4, 4],
    [0, 4, 4],
  ];

  it("detects prepared drawn canvases from planner runs", () => {
    expect(floorHasDrawnCanvas({ latest_planner_run: { pipeline_version: "drawn" } })).toBe(true);
    expect(floorHasDrawnCanvas({ latest_planner_run: null })).toBe(false);
  });

  it("requires interior cells for minimum drawn content", () => {
    expect(hasMinimumDrawnContent(blankStruct)).toBe(false);
    expect(hasMinimumDrawnContent(drawnStruct)).toBe(true);
    expect(countStructCells(drawnStruct, 4)).toBe(4);
  });

  it("gates draw step 0 on interior cells", () => {
    expect(isDrawStepReady(blankStruct, 0)).toBe(false);
    expect(isDrawStepReady(drawnStruct, 0)).toBe(true);
    expect(isDrawStepReady(drawnStruct, 1)).toBe(true);
  });
});
