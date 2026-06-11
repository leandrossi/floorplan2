"use client";

import { useEffect, useMemo, useRef, useState, type PointerEvent } from "react";
import styles from "./Journey.module.css";

export type MatrixCell = [number, number];
export type MatrixPaintTool = "cell" | "line" | "area";
export type MatrixInteractionMode = "view" | "paint" | "main_entry" | "electric_board";

export type MatrixDeviceMarker = {
  key: string;
  label: string;
  typeLabel: string;
  deviceType: string;
  cell: MatrixCell;
};

export type MatrixValidationCells = {
  error?: MatrixCell[];
  warningShort?: MatrixCell[];
  warningLong?: MatrixCell[];
};

type DeviceVisualOffset = {
  dx: number;
  dy: number;
};

type Rect = {
  left: number;
  top: number;
  right: number;
  bottom: number;
};

type DeviceVisualPlacement = {
  key: string;
  anchorX: number;
  anchorY: number;
  centerX: number;
  centerY: number;
  iconSize: number;
  badgeSize: number;
  bounds: Rect;
  isCallout: boolean;
};

type VisibleLayers = {
  rooms: boolean;
  inferredRooms: boolean;
  validation: boolean;
  markers: boolean;
  devices: boolean;
};

type HighlightedRoom = {
  source: string;
  rawId: number;
};

// Sentinel paint value: draw a full room (wall perimeter + interior fill) from
// one area drag. Negative so it never collides with real struct codes (0..4).
export const ROOM_PAINT_VALUE = -1;

const MAX_CANVAS_PIXELS = 4_000_000;
const MIN_CELL_RENDER_SCALE = 2;
const MAX_CELL_RENDER_SCALE = 12;

type MatrixViewportProps = {
  struct: number[][] | null;
  rooms?: number[][] | null;
  roomsInferred?: number[][] | null;
  validationCells?: MatrixValidationCells | null;
  mode?: MatrixInteractionMode;
  paintTool?: MatrixPaintTool;
  paintValue?: number;
  mainEntry?: number[] | null;
  electricBoard?: number[] | null;
  devices?: MatrixDeviceMarker[];
  activeDeviceKey?: string | null;
  highlightedRoom?: HighlightedRoom | null;
  showRoomLayers?: boolean;
  showDeviceToggle?: boolean;
  ariaLabel?: string;
  emptyLabel?: string;
  onPick?: (cell: number[]) => void;
  onPaint?: (cells: MatrixCell[], value: number) => void;
  onDeviceSelect?: (key: string) => void;
};

const DEFAULT_LAYERS: VisibleLayers = {
  rooms: true,
  inferredRooms: false,
  validation: true,
  markers: true,
  devices: true,
};

type ZoomValue = "fit" | 2 | 4 | 6 | 8;

export function MatrixViewport({
  struct,
  rooms = null,
  roomsInferred = null,
  validationCells = null,
  mode = "view",
  paintTool = "cell",
  paintValue = 1,
  mainEntry = null,
  electricBoard = null,
  devices = [],
  activeDeviceKey = null,
  highlightedRoom = null,
  showRoomLayers = true,
  showDeviceToggle = true,
  ariaLabel = "Floorplan matrix",
  emptyLabel = "Loading the floorplan matrix...",
  onPick,
  onPaint,
  onDeviceSelect,
}: MatrixViewportProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const drawingRef = useRef(false);
  const dragStartRef = useRef<MatrixCell | null>(null);
  const lastPaintedRef = useRef<string | null>(null);
  const previewCellsRef = useRef<MatrixCell[]>([]);
  const devicePlacementsRef = useRef<Record<string, DeviceVisualPlacement>>({});
  const deviceImagesRef = useRef<Record<string, HTMLImageElement>>({});
  const [previewCells, setPreviewCells] = useState<MatrixCell[]>([]);
  const [hoveredCell, setHoveredCell] = useState<MatrixCell | null>(null);
  const [zoom, setZoom] = useState<ZoomValue>("fit");
  const [iconVersion, setIconVersion] = useState(0);
  const [visibleLayers, setVisibleLayers] = useState<VisibleLayers>(DEFAULT_LAYERS);

  const gridHeight = struct?.length ?? 0;
  const gridWidth = struct?.[0]?.length ?? 0;
  const hasRooms = showRoomLayers && Boolean(rooms?.length);
  const hasInferredRooms = useMemo(
    () => showRoomLayers && Boolean(roomsInferred?.some((row) => row?.some((value) => value !== 0))),
    [roomsInferred, showRoomLayers],
  );
  const hasValidation = Boolean(
    validationCells?.error?.length || validationCells?.warningShort?.length || validationCells?.warningLong?.length,
  );
  const hasMarkers = Boolean(mainEntry || electricBoard);
  const hasDevices = devices.length > 0;
  const hoveredInfo = useMemo(
    () => describeCell(hoveredCell, struct, rooms, roomsInferred),
    [hoveredCell, struct, rooms, roomsInferred],
  );
  const deviceTypes = useMemo(() => Array.from(new Set(devices.map((device) => device.deviceType))), [devices]);

  useEffect(() => {
    let cancelled = false;

    for (const deviceType of deviceTypes) {
      if (deviceImagesRef.current[deviceType]) continue;

      const image = new Image();
      image.onload = () => {
        if (!cancelled) setIconVersion((current) => current + 1);
      };
      image.src = deviceImageSrc(deviceType);
      deviceImagesRef.current[deviceType] = image;
    }

    return () => {
      cancelled = true;
    };
  }, [deviceTypes]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !struct?.length || !struct[0]?.length) return;

    const height = struct.length;
    const width = struct[0].length;
    const renderScale = cellRenderScale(width, height);
    canvas.width = width * renderScale;
    canvas.height = height * renderScale;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.setTransform(renderScale, 0, 0, renderScale, 0, 0);
    ctx.imageSmoothingEnabled = false;

    const image = ctx.createImageData(width, height);
    for (let row = 0; row < height; row += 1) {
      for (let col = 0; col < width; col += 1) {
        const offset = (row * width + col) * 4;
        let color = colorForCell(struct[row]?.[col] ?? 0);
        const roomId = rooms?.[row]?.[col] ?? 0;
        const inferredRoomId = roomsInferred?.[row]?.[col] ?? 0;

        if (showRoomLayers && visibleLayers.rooms && roomId > 0 && struct[row]?.[col] === 4) {
          color = blendRgb(color, colorForRoom(roomId), 0.24);
        }
        if (showRoomLayers && visibleLayers.inferredRooms && inferredRoomId !== 0 && roomId <= 0 && struct[row]?.[col] === 4) {
          color = blendRgb(color, [124, 58, 237], 0.2);
        }
        if (isHighlightedRoomCell(highlightedRoom, roomId, inferredRoomId, struct[row]?.[col] ?? 0)) {
          color = blendRgb(color, [20, 184, 166], 0.56);
        }

        image.data[offset] = color[0];
        image.data[offset + 1] = color[1];
        image.data[offset + 2] = color[2];
        image.data[offset + 3] = 255;
      }
    }

    const baseCanvas = document.createElement("canvas");
    baseCanvas.width = width;
    baseCanvas.height = height;
    const baseCtx = baseCanvas.getContext("2d");
    if (!baseCtx) return;
    baseCtx.putImageData(image, 0, 0);
    ctx.drawImage(baseCanvas, 0, 0, width, height);

    if (visibleLayers.validation && validationCells) {
      drawValidationCells(ctx, validationCells.warningLong ?? [], "rgba(234, 179, 8, 0.42)");
      drawValidationCells(ctx, validationCells.warningShort ?? [], "rgba(249, 115, 22, 0.5)");
      drawValidationCells(ctx, validationCells.error ?? [], "rgba(239, 68, 68, 0.62)");
    }

    if (mode === "paint" && previewCells.length) {
      drawPaintPreview(ctx, previewCells, paintValue);
    }

    if (visibleLayers.devices) {
      const devicePlacements = computeDeviceVisualPlacements(devices, struct, width, height, activeDeviceKey);
      devicePlacementsRef.current = devicePlacements;
      drawDeviceAnchorsAndLeaders(ctx, devicePlacements, activeDeviceKey);
      for (const device of devices) {
        const placement = devicePlacements[device.key];
        if (!placement) continue;
        drawDeviceMarker(
          ctx,
          device,
          device.key === activeDeviceKey,
          deviceImagesRef.current,
          placement,
        );
      }
    } else {
      devicePlacementsRef.current = {};
    }

    if (visibleLayers.markers) {
      drawMarker(ctx, mainEntry, "#ef4444", width, height);
      drawMarker(ctx, electricBoard, "#2563eb", width, height);
    }
  }, [
    struct,
    rooms,
    roomsInferred,
    validationCells,
    mainEntry,
    electricBoard,
    devices,
    activeDeviceKey,
    highlightedRoom,
    mode,
    paintValue,
    previewCells,
    visibleLayers,
    showRoomLayers,
    iconVersion,
  ]);

  function cellFromPointer(event: PointerEvent<HTMLCanvasElement>): MatrixCell | null {
    if (!struct?.length || !struct[0]?.length) return null;

    const point = matrixPointFromPointer(event);
    if (!point) return null;
    const col = clamp(
      Math.floor(point.x),
      0,
      struct[0].length - 1,
    );
    const row = clamp(
      Math.floor(point.y),
      0,
      struct.length - 1,
    );
    return [row, col];
  }

  function matrixPointFromPointer(event: PointerEvent<HTMLCanvasElement>): { x: number; y: number } | null {
    if (!struct?.length || !struct[0]?.length) return null;

    const canvas = event.currentTarget;
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((event.clientX - rect.left) / rect.width) * struct[0].length,
      y: ((event.clientY - rect.top) / rect.height) * struct.length,
    };
  }

  function updatePreview(cells: MatrixCell[]) {
    previewCellsRef.current = cells;
    setPreviewCells(cells);
  }

  function handlePointerDown(event: PointerEvent<HTMLCanvasElement>) {
    const cell = cellFromPointer(event);
    if (!cell || !struct?.length) return;

    const [row, col] = cell;
    const cellValue = struct[row]?.[col];

    if (mode === "view") {
      const point = matrixPointFromPointer(event);
      const device =
        findDeviceAtPoint(point, devices, devicePlacementsRef.current) ??
        devices.find((item) => item.cell[0] === row && item.cell[1] === col);
      if (device) onDeviceSelect?.(device.key);
      return;
    }

    if (mode === "main_entry") {
      if (cellValue === 3) onPick?.([row, col]);
      return;
    }
    if (mode === "electric_board") {
      if (cellValue === 4) onPick?.([row, col]);
      return;
    }

    event.currentTarget.setPointerCapture(event.pointerId);
    drawingRef.current = true;
    dragStartRef.current = cell;
    lastPaintedRef.current = cellKey(row, col);
    updatePreview([cell]);

    if (paintTool === "cell") {
      onPaint?.([cell], paintValue);
    }
  }

  function handlePointerMove(event: PointerEvent<HTMLCanvasElement>) {
    const cell = cellFromPointer(event);
    setHoveredCell(cell);
    if (!drawingRef.current || mode !== "paint" || !cell) return;

    if (paintTool === "cell") {
      const key = cellKey(cell[0], cell[1]);
      updatePreview([cell]);
      if (key !== lastPaintedRef.current) {
        lastPaintedRef.current = key;
        onPaint?.([cell], paintValue);
      }
      return;
    }

    const dragStart = dragStartRef.current;
    if (!dragStart) return;
    updatePreview(paintTool === "line" ? lineCells(dragStart, cell) : areaCells(dragStart, cell));
  }

  function finishPointer(event: PointerEvent<HTMLCanvasElement>) {
    if (!drawingRef.current) return;

    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }

    if (mode === "paint" && paintTool !== "cell" && previewCellsRef.current.length) {
      onPaint?.(previewCellsRef.current, paintValue);
    }

    drawingRef.current = false;
    dragStartRef.current = null;
    lastPaintedRef.current = null;
    updatePreview([]);
  }

  function toggleLayer(layer: keyof VisibleLayers) {
    setVisibleLayers((current) => ({ ...current, [layer]: !current[layer] }));
  }

  if (!struct) {
    return <div className={styles.matrixEmpty}>{emptyLabel}</div>;
  }

  const zoomStyle =
    zoom === "fit"
      ? { width: "100%" }
      : {
          width: `${Math.max(gridWidth * zoom, gridWidth)}px`,
          height: `${Math.max(gridHeight * zoom, gridHeight)}px`,
        };

  return (
    <div className={styles.matrixFrame}>
      <div className={styles.matrixToolbar}>
        <div className={styles.matrixLayerToggles}>
          {hasRooms ? (
            <button
              className={visibleLayers.rooms ? styles.matrixToolbarActive : ""}
              type="button"
              onClick={() => toggleLayer("rooms")}
            >
              Rooms
            </button>
          ) : null}
          {hasInferredRooms ? (
            <button
              className={visibleLayers.inferredRooms ? styles.matrixToolbarActive : ""}
              type="button"
              onClick={() => toggleLayer("inferredRooms")}
            >
              Inferred
            </button>
          ) : null}
          {hasValidation ? (
            <button
              className={visibleLayers.validation ? styles.matrixToolbarActive : ""}
              type="button"
              onClick={() => toggleLayer("validation")}
            >
              Checks
            </button>
          ) : null}
          {hasMarkers ? (
            <button
              className={visibleLayers.markers ? styles.matrixToolbarActive : ""}
              type="button"
              onClick={() => toggleLayer("markers")}
            >
              Markers
            </button>
          ) : null}
          {hasDevices && showDeviceToggle ? (
            <button
              className={visibleLayers.devices ? styles.matrixToolbarActive : ""}
              type="button"
              onClick={() => toggleLayer("devices")}
            >
              Devices
            </button>
          ) : null}
        </div>
        <div className={styles.matrixZoom}>
          {(["fit", 2, 4, 6, 8] as const).map((value) => (
            <button
              className={zoom === value ? styles.matrixToolbarActive : ""}
              key={value}
              type="button"
              onClick={() => setZoom(value)}
            >
              {value === "fit" ? "Fit" : `${value}x`}
            </button>
          ))}
        </div>
      </div>
      <div className={styles.matrixScroll}>
        <canvas
          ref={canvasRef}
          aria-label={ariaLabel}
          className={styles.matrixCanvas}
          data-mode={mode}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={finishPointer}
          onPointerCancel={finishPointer}
          onPointerLeave={() => setHoveredCell(null)}
          style={zoomStyle}
        />
      </div>
      <div className={styles.matrixMeta}>
        <span>{hoveredInfo}</span>
        <span>
          {gridHeight} x {gridWidth} cells
        </span>
      </div>
    </div>
  );
}

function describeCell(
  cell: MatrixCell | null,
  struct: number[][] | null,
  rooms?: number[][] | null,
  roomsInferred?: number[][] | null,
): string {
  if (!cell || !struct?.length) return "Hover a cell to inspect it.";
  const [row, col] = cell;
  const cellType = labelForCell(struct[row]?.[col] ?? 0);
  const room = rooms?.[row]?.[col] ?? 0;
  const inferred = roomsInferred?.[row]?.[col] ?? 0;
  const roomText = room > 0 ? `room ${room}` : inferred !== 0 ? `inferred room ${Math.abs(inferred)}` : "no room";
  return `row ${row}, col ${col}: ${cellType}, ${roomText}`;
}

function colorForCell(value: number): [number, number, number] {
  if (value === 1) return [31, 41, 55];
  if (value === 2) return [56, 189, 248];
  if (value === 3) return [245, 158, 11];
  if (value === 4) return [248, 250, 252];
  return [226, 232, 240];
}

function labelForCell(value: number): string {
  if (value === 1) return "wall";
  if (value === 2) return "window";
  if (value === 3) return "door";
  if (value === 4) return "interior";
  return "outdoor";
}

function colorForRoom(roomId: number): [number, number, number] {
  const hue = (roomId * 47) % 360;
  return hslToRgb(hue, 72, 58);
}

function isHighlightedRoomCell(
  highlightedRoom: HighlightedRoom | null,
  roomId: number,
  inferredRoomId: number,
  cellValue: number,
): boolean {
  if (!highlightedRoom || cellValue !== 4) return false;
  if (highlightedRoom.source === "detected") return roomId === highlightedRoom.rawId;
  if (highlightedRoom.source === "inferred") {
    return inferredRoomId !== 0 && Math.abs(inferredRoomId) === Math.abs(highlightedRoom.rawId);
  }
  return false;
}

function hslToRgb(h: number, s: number, l: number): [number, number, number] {
  const saturation = s / 100;
  const lightness = l / 100;
  const chroma = (1 - Math.abs(2 * lightness - 1)) * saturation;
  const x = chroma * (1 - Math.abs(((h / 60) % 2) - 1));
  const m = lightness - chroma / 2;
  let r = 0;
  let g = 0;
  let b = 0;

  if (h < 60) [r, g, b] = [chroma, x, 0];
  else if (h < 120) [r, g, b] = [x, chroma, 0];
  else if (h < 180) [r, g, b] = [0, chroma, x];
  else if (h < 240) [r, g, b] = [0, x, chroma];
  else if (h < 300) [r, g, b] = [x, 0, chroma];
  else [r, g, b] = [chroma, 0, x];

  return [Math.round((r + m) * 255), Math.round((g + m) * 255), Math.round((b + m) * 255)];
}

function blendRgb(
  base: [number, number, number],
  overlay: [number, number, number],
  alpha: number,
): [number, number, number] {
  return [
    Math.round(base[0] * (1 - alpha) + overlay[0] * alpha),
    Math.round(base[1] * (1 - alpha) + overlay[1] * alpha),
    Math.round(base[2] * (1 - alpha) + overlay[2] * alpha),
  ];
}

function cellRenderScale(width: number, height: number): number {
  const scaleBudget = Math.floor(Math.sqrt(MAX_CANVAS_PIXELS / Math.max(1, width * height)));
  return clamp(scaleBudget, MIN_CELL_RENDER_SCALE, MAX_CELL_RENDER_SCALE);
}

function drawValidationCells(ctx: CanvasRenderingContext2D, cells: MatrixCell[], fillStyle: string) {
  ctx.save();
  ctx.fillStyle = fillStyle;
  for (const [row, col] of cells) {
    ctx.fillRect(col, row, 1, 1);
  }
  ctx.restore();
}

function drawPaintPreview(ctx: CanvasRenderingContext2D, cells: MatrixCell[], value: number) {
  ctx.save();
  ctx.strokeStyle = "rgba(37, 99, 235, 0.85)";
  ctx.lineWidth = 1;

  if (value === ROOM_PAINT_VALUE) {
    const bbox = boundingBox(cells);
    for (const [row, col] of cells) {
      const isBorder =
        bbox !== null &&
        (row === bbox.minRow || row === bbox.maxRow || col === bbox.minCol || col === bbox.maxCol);
      const color = colorForCell(isBorder ? 1 : 4);
      ctx.fillStyle = `rgba(${color[0]}, ${color[1]}, ${color[2]}, 0.82)`;
      ctx.fillRect(col, row, 1, 1);
      ctx.strokeRect(col, row, 1, 1);
    }
    ctx.restore();
    return;
  }

  const color = colorForCell(value);
  ctx.fillStyle = `rgba(${color[0]}, ${color[1]}, ${color[2]}, 0.78)`;
  for (const [row, col] of cells) {
    ctx.fillRect(col, row, 1, 1);
    ctx.strokeRect(col, row, 1, 1);
  }
  ctx.restore();
}

function boundingBox(cells: MatrixCell[]): { minRow: number; maxRow: number; minCol: number; maxCol: number } | null {
  if (!cells.length) return null;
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
  return { minRow, maxRow, minCol, maxCol };
}

function drawMarker(
  ctx: CanvasRenderingContext2D,
  cell: number[] | null,
  color: string,
  width: number,
  height: number,
) {
  if (!cell || cell.length !== 2) return;
  const row = cell[0];
  const col = cell[1];
  if (row < 0 || row >= height || col < 0 || col >= width) return;

  const radius = Math.max(2, Math.floor(Math.min(width, height) * 0.012));
  ctx.save();
  ctx.fillStyle = color;
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = Math.max(1, Math.floor(radius / 2));
  ctx.beginPath();
  ctx.arc(col + 0.5, row + 0.5, radius, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  ctx.restore();
}

function drawDeviceMarker(
  ctx: CanvasRenderingContext2D,
  device: MatrixDeviceMarker,
  active: boolean,
  deviceImages: Record<string, HTMLImageElement>,
  placement: DeviceVisualPlacement,
) {
  const { centerX, centerY, iconSize, badgeSize } = placement;
  const image = deviceImages[device.deviceType];

  ctx.save();
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = "high";

  ctx.fillStyle = "#ffffff";
  ctx.strokeStyle = active ? "#ef4444" : "rgba(15, 23, 42, 0.26)";
  ctx.lineWidth = active ? Math.max(0.45, iconSize * 0.08) : Math.max(0.35, iconSize * 0.055);
  ctx.shadowColor = "rgba(15, 23, 42, 0.24)";
  ctx.shadowBlur = Math.max(0.3, iconSize * 0.08);
  ctx.shadowOffsetY = Math.max(0.15, iconSize * 0.035);
  ctx.beginPath();
  ctx.roundRect(centerX - badgeSize / 2, centerY - badgeSize / 2, badgeSize, badgeSize, badgeSize * 0.24);
  ctx.fill();
  ctx.shadowColor = "transparent";
  ctx.stroke();

  if (active) {
    ctx.strokeStyle = "rgba(239, 68, 68, 0.34)";
    ctx.lineWidth = Math.max(0.35, iconSize * 0.055);
    ctx.beginPath();
    ctx.roundRect(centerX - badgeSize * 0.68, centerY - badgeSize * 0.68, badgeSize * 1.36, badgeSize * 1.36, badgeSize * 0.32);
    ctx.stroke();
  }

  if (image?.complete && image.naturalWidth > 0) {
    ctx.drawImage(image, centerX - iconSize / 2, centerY - iconSize / 2, iconSize, iconSize);
  } else {
    ctx.strokeStyle = active ? "#ef4444" : "#94a3b8";
    ctx.lineWidth = Math.max(0.35, iconSize * 0.07);
    ctx.beginPath();
    ctx.arc(centerX, centerY, iconSize * 0.32, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.restore();
}

function deviceMarkerIconSize(width: number, height: number, active: boolean): number {
  const baseSize = Math.round(Math.min(width, height) * (active ? 0.074 : 0.062));
  return clamp(baseSize, active ? 8 : 6, active ? 12 : 10);
}

function computeDeviceVisualPlacements(
  devices: MatrixDeviceMarker[],
  struct: number[][],
  width: number,
  height: number,
  activeDeviceKey: string | null,
): Record<string, DeviceVisualPlacement> {
  const placements: Record<string, DeviceVisualPlacement> = {};
  const placed: DeviceVisualPlacement[] = [];
  const byCell = new Map<string, MatrixDeviceMarker[]>();

  for (const device of devices) {
    const [row, col] = device.cell;
    const key = cellKey(row, col);
    byCell.set(key, [...(byCell.get(key) ?? []), device]);
  }

  for (const group of Array.from(byCell.values()).sort(compareDeviceGroups)) {
    const sortedGroup = sortDevicesForVisualPriority(group);
    const isCluster = group.length > 1;

    if (group.length === 1) {
      const device = group[0];
      const centered = centeredDevicePlacement(device, width, height, activeDeviceKey, false);
      if (!hasAnyOverlap(centered.bounds, placed.map((item) => item.bounds))) {
        placements[device.key] = centered;
        placed.push(centered);
        continue;
      }
    }

    for (const device of sortedGroup) {
      const placement = bestCalloutPlacement(
        device,
        struct,
        width,
        height,
        activeDeviceKey,
        placed.map((item) => item.bounds),
        isCluster,
      );
      placements[device.key] = placement;
      placed.push(placement);
    }
  }

  return placements;
}

function compareDeviceGroups(left: MatrixDeviceMarker[], right: MatrixDeviceMarker[]): number {
  const [leftRow, leftCol] = left[0].cell;
  const [rightRow, rightCol] = right[0].cell;
  return leftRow - rightRow || leftCol - rightCol;
}

function centeredDevicePlacement(
  device: MatrixDeviceMarker,
  width: number,
  height: number,
  activeDeviceKey: string | null,
  isCallout: boolean,
): DeviceVisualPlacement {
  const [row, col] = device.cell;
  const iconSize = deviceMarkerIconSize(width, height, device.key === activeDeviceKey);
  const badgeSize = iconSize * 1.34;
  const anchorX = col + 0.5;
  const anchorY = row + 0.5;
  const center = clampBadgeCenter(anchorX, anchorY, badgeSize, width, height);

  return {
    key: device.key,
    anchorX,
    anchorY,
    centerX: center.x,
    centerY: center.y,
    iconSize,
    badgeSize,
    bounds: rectAround(center.x, center.y, badgeSize),
    isCallout,
  };
}

function bestCalloutPlacement(
  device: MatrixDeviceMarker,
  struct: number[][],
  width: number,
  height: number,
  activeDeviceKey: string | null,
  occupiedBounds: Rect[],
  forceCallout: boolean,
): DeviceVisualPlacement {
  if (forceCallout && normalizeDeviceType(device.deviceType) === "magnetic") {
    return centeredDevicePlacement(device, width, height, activeDeviceKey, false);
  }

  const [row, col] = device.cell;
  const anchorX = col + 0.5;
  const anchorY = row + 0.5;
  const iconSize = deviceMarkerIconSize(width, height, device.key === activeDeviceKey);
  const badgeSize = iconSize * 1.34;
  const baseDistance = badgeSize * 1.08;
  const candidates = deviceCandidateOffsets(device, struct, forceCallout);
  let bestPlacement: DeviceVisualPlacement | null = null;
  let bestScore = Number.POSITIVE_INFINITY;

  candidates.forEach((offset, index) => {
    for (const ring of [1, 1.42, 1.84, 2.26]) {
      const x = anchorX + offset.dx * baseDistance * ring;
      const y = anchorY + offset.dy * baseDistance * ring;
      const center = clampBadgeCenter(x, y, badgeSize, width, height);
      const bounds = rectAround(center.x, center.y, badgeSize);
      const overlap = occupiedBounds.reduce((sum, rect) => sum + overlapArea(bounds, rect), 0);
      const directionDrift = Math.hypot(center.x - x, center.y - y);
      const distance = Math.hypot(center.x - anchorX, center.y - anchorY);
      const score = overlap * 1000 + directionDrift * 80 + index * 10 + Math.abs(distance - baseDistance * ring);
      const placement: DeviceVisualPlacement = {
        key: device.key,
        anchorX,
        anchorY,
        centerX: center.x,
        centerY: center.y,
        iconSize,
        badgeSize,
        bounds,
        isCallout: distance > badgeSize * 0.22,
      };

      if (score < bestScore) {
        bestPlacement = placement;
        bestScore = score;
      }
      if (overlap === 0 && directionDrift < 0.01) return;
    }
  });

  return bestPlacement ?? centeredDevicePlacement(device, width, height, activeDeviceKey, false);
}

function deviceCandidateOffsets(
  device: MatrixDeviceMarker,
  struct: number[][],
  forceCallout: boolean,
): DeviceVisualOffset[] {
  const preferred = preferredDeviceOffsets(device, struct, forceCallout);
  const seen = new Set<string>();
  const out: DeviceVisualOffset[] = [];

  for (const offset of [...preferred, ...DEVICE_OFFSET_SLOTS]) {
    const normalized = normalizeOffset(offset);
    const key = offsetKey(normalized);
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(normalized);
  }

  return out.length ? out : [{ dx: 1, dy: 0 }];
}

function sortDevicesForVisualPriority(devices: MatrixDeviceMarker[]): MatrixDeviceMarker[] {
  return [...devices].sort((left, right) => deviceVisualPriority(left.deviceType) - deviceVisualPriority(right.deviceType));
}

function deviceVisualPriority(deviceType: string): number {
  const type = normalizeDeviceType(deviceType);
  if (type === "magnetic") return 0;
  if (type === "keyboard" || type === "keypad") return 1;
  if (type === "siren_outdoor") return 2;
  if (type === "siren_indoor") return 3;
  if (type === "panel") return 4;
  return 5;
}

function preferredDeviceOffsets(device: MatrixDeviceMarker, struct: number[][], forceCallout: boolean): DeviceVisualOffset[] {
  const [row, col] = device.cell;
  const type = normalizeDeviceType(device.deviceType);
  const interior = neighborDirection(struct, row, col, [4]);
  const outdoor = neighborDirection(struct, row, col, [0]);

  if (type === "magnetic") return [{ dx: 0, dy: 0 }, ...DEVICE_OFFSET_SLOTS];
  if (type === "siren_outdoor") return [outdoor ?? { dx: 0, dy: -1 }, ...DEVICE_OFFSET_SLOTS];
  if (type === "keyboard" || type === "keypad") return [interior ?? { dx: 1, dy: 0 }, ...DEVICE_OFFSET_SLOTS];
  if (type === "siren_indoor") return [rotateOffset(interior ?? { dx: -1, dy: 0 }), interior ?? { dx: -1, dy: 0 }, ...DEVICE_OFFSET_SLOTS];
  if (type === "panel") return [interior ?? { dx: 0, dy: 1 }, ...DEVICE_OFFSET_SLOTS];
  return [interior ?? { dx: 1, dy: 1 }, ...DEVICE_OFFSET_SLOTS];
}

const DEVICE_OFFSET_SLOTS: DeviceVisualOffset[] = [
  { dx: 0, dy: -1 },
  { dx: 1, dy: 0 },
  { dx: 0, dy: 1 },
  { dx: -1, dy: 0 },
  normalizeOffset({ dx: 1, dy: -1 }),
  normalizeOffset({ dx: 1, dy: 1 }),
  normalizeOffset({ dx: -1, dy: 1 }),
  normalizeOffset({ dx: -1, dy: -1 }),
];

function neighborDirection(
  struct: number[][],
  row: number,
  col: number,
  targets: number[],
): DeviceVisualOffset | null {
  const neighbors: Array<[number, number, DeviceVisualOffset]> = [
    [row - 1, col, { dx: 0, dy: -1 }],
    [row, col + 1, { dx: 1, dy: 0 }],
    [row + 1, col, { dx: 0, dy: 1 }],
    [row, col - 1, { dx: -1, dy: 0 }],
  ];

  for (const [nextRow, nextCol, direction] of neighbors) {
    if (targets.includes(struct[nextRow]?.[nextCol] ?? -1)) return direction;
  }

  return null;
}

function rotateOffset(offset: DeviceVisualOffset): DeviceVisualOffset {
  return { dx: -offset.dy, dy: offset.dx };
}

function normalizeOffset(offset: DeviceVisualOffset): DeviceVisualOffset {
  const length = Math.hypot(offset.dx, offset.dy);
  if (length === 0) return { dx: 0, dy: 0 };
  return { dx: offset.dx / length, dy: offset.dy / length };
}

function offsetKey(offset: DeviceVisualOffset): string {
  return `${Math.round(offset.dx * 100)}:${Math.round(offset.dy * 100)}`;
}

function normalizeDeviceType(deviceType: string): string {
  const type = deviceType.toLowerCase();
  if (type.startsWith("siren") && type.includes("outdoor")) return "siren_outdoor";
  if (type.startsWith("siren") && type.includes("indoor")) return "siren_indoor";
  return type;
}

function drawDeviceAnchorsAndLeaders(
  ctx: CanvasRenderingContext2D,
  placements: Record<string, DeviceVisualPlacement>,
  activeDeviceKey: string | null,
) {
  const anchors = new Map<string, DeviceVisualPlacement>();

  ctx.save();
  for (const placement of Object.values(placements)) {
    if (!placement.isCallout) continue;
    const active = placement.key === activeDeviceKey;
    ctx.strokeStyle = active ? "rgba(239, 68, 68, 0.72)" : "rgba(15, 23, 42, 0.3)";
    ctx.lineWidth = active ? 0.42 : 0.26;
    ctx.beginPath();
    ctx.moveTo(placement.anchorX, placement.anchorY);
    ctx.lineTo(placement.centerX, placement.centerY);
    ctx.stroke();
    anchors.set(`${placement.anchorY}:${placement.anchorX}`, placement);
  }

  for (const placement of anchors.values()) {
    ctx.fillStyle = "rgba(15, 23, 42, 0.76)";
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 0.28;
    ctx.beginPath();
    ctx.arc(placement.anchorX, placement.anchorY, 0.58, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();
}

function findDeviceAtPoint(
  point: { x: number; y: number } | null,
  devices: MatrixDeviceMarker[],
  placements: Record<string, DeviceVisualPlacement>,
): MatrixDeviceMarker | null {
  if (!point) return null;

  const hit = Object.values(placements)
    .filter((placement) => pointInRect(point, expandRect(placement.bounds, 0.75)))
    .sort((left, right) => distanceToPlacement(point, left) - distanceToPlacement(point, right))[0];

  if (hit) return devices.find((device) => device.key === hit.key) ?? null;

  return null;
}

function clampBadgeCenter(x: number, y: number, badgeSize: number, width: number, height: number): { x: number; y: number } {
  const half = badgeSize / 2;
  return {
    x: clamp(x, half, Math.max(half, width - half)),
    y: clamp(y, half, Math.max(half, height - half)),
  };
}

function rectAround(centerX: number, centerY: number, size: number): Rect {
  const half = size / 2;
  return {
    left: centerX - half,
    top: centerY - half,
    right: centerX + half,
    bottom: centerY + half,
  };
}

function expandRect(rect: Rect, amount: number): Rect {
  return {
    left: rect.left - amount,
    top: rect.top - amount,
    right: rect.right + amount,
    bottom: rect.bottom + amount,
  };
}

function pointInRect(point: { x: number; y: number }, rect: Rect): boolean {
  return point.x >= rect.left && point.x <= rect.right && point.y >= rect.top && point.y <= rect.bottom;
}

function distanceToPlacement(point: { x: number; y: number }, placement: DeviceVisualPlacement): number {
  return Math.hypot(point.x - placement.centerX, point.y - placement.centerY);
}

function overlapArea(left: Rect, right: Rect): number {
  const width = Math.max(0, Math.min(left.right, right.right) - Math.max(left.left, right.left));
  const height = Math.max(0, Math.min(left.bottom, right.bottom) - Math.max(left.top, right.top));
  return width * height;
}

function hasAnyOverlap(rect: Rect, others: Rect[]): boolean {
  return others.some((other) => overlapArea(rect, other) > 0);
}

export function deviceImageSrc(deviceType: string): string {
  const normalized = deviceType.toLowerCase();
  if (normalized === "panel") return "/device-assets/panel.png";
  if (normalized === "keyboard") return "/device-assets/keyboard.png";
  if (normalized === "magnetic") return "/device-assets/magnetic.png";
  if (normalized === "pir" || normalized === "pircam") return "/device-assets/pir.png";
  if (normalized === "siren_indoor") return "/device-assets/siren-indoor.png";
  if (normalized === "siren_outdoor" || normalized.startsWith("siren")) return "/device-assets/siren-outdoor.png";
  return "/device-assets/pir.png";
}

function cellKey(row: number, col: number): string {
  return `${row}:${col}`;
}

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

function uniqueCells(cells: MatrixCell[]): MatrixCell[] {
  const seen = new Set<string>();
  const out: MatrixCell[] = [];
  for (const cell of cells) {
    const key = cellKey(cell[0], cell[1]);
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(cell);
  }
  return out;
}

function lineCells(start: MatrixCell, end: MatrixCell): MatrixCell[] {
  const [row0, col0] = start;
  const [row1, col1] = end;
  const steps = Math.max(Math.abs(row1 - row0), Math.abs(col1 - col0));
  if (steps === 0) return [start];

  const cells: MatrixCell[] = [];
  for (let step = 0; step <= steps; step += 1) {
    const row = Math.round(row0 + ((row1 - row0) * step) / steps);
    const col = Math.round(col0 + ((col1 - col0) * step) / steps);
    cells.push([row, col]);
  }
  return uniqueCells(cells);
}

function areaCells(start: MatrixCell, end: MatrixCell): MatrixCell[] {
  const minRow = Math.min(start[0], end[0]);
  const maxRow = Math.max(start[0], end[0]);
  const minCol = Math.min(start[1], end[1]);
  const maxCol = Math.max(start[1], end[1]);
  const cells: MatrixCell[] = [];
  for (let row = minRow; row <= maxRow; row += 1) {
    for (let col = minCol; col <= maxCol; col += 1) {
      cells.push([row, col]);
    }
  }
  return cells;
}
