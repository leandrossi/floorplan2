"use client";

import type { FloorplanSourceType, ProjectFloor, TemplateCandidate } from "@/lib/types";
import { ApiError } from "@/lib/api";
import { assetUrl } from "@/lib/assetUrl";
import { Button } from "@/components/ui/Button";
import styles from "./Journey.module.css";

function methodPendingLabel(source: FloorplanSourceType): string {
  switch (source) {
    case "upload":
      return "file upload";
    case "generated":
      return "plan selection";
    case "template":
      return "template selection";
    case "drawn":
      return "drawing";
  }
}

function methodConfiguredLabel(source: FloorplanSourceType): string {
  switch (source) {
    case "upload":
      return "File saved";
    case "generated":
      return "Plan selected";
    case "template":
      return "Template selected";
    case "drawn":
      return "Drawing saved";
  }
}

export function getFloorStatusLabel(
  floor: ProjectFloor,
  globalSource: FloorplanSourceType | null,
): string {
  switch (floor.status) {
    case "pending_source":
      return globalSource ? `Needs ${methodPendingLabel(globalSource)}` : "Needs setup";
    case "source_configured":
      return globalSource ? methodConfiguredLabel(globalSource) : "Ready to analyze";
    case "processing":
      return "Analyzing…";
    case "ready_for_review":
      return "Ready";
    case "approved":
      return "Approved";
    default:
      return floor.status;
  }
}

export function countConfiguredFloors(floors: ProjectFloor[]): number {
  return floors.filter((floor) => floor.status !== "pending_source").length;
}

export function countAnalyzedFloors(floors: ProjectFloor[]): number {
  return floors.filter((floor) => floor.status === "ready_for_review" || floor.status === "approved").length;
}

export function floorSetupChecklistMessage(floors: ProjectFloor[], processing = false): string {
  const total = floors.length;
  const analyzed = countAnalyzedFloors(floors);
  const configured = countConfiguredFloors(floors);
  if (processing) {
    return "Analyzing your floorplans…";
  }
  if (analyzed > 0 && analyzed < total) {
    return `${analyzed} of ${total} floors analyzed`;
  }
  return `${configured} of ${total} floor${total === 1 ? "" : "s"} configured`;
}

export function floorBatchErrorMessage(error: unknown, floors: ProjectFloor[], fallback: string): string {
  if (!(error instanceof ApiError)) {
    return error instanceof Error ? error.message : fallback;
  }

  const outer = error.detail;
  if (typeof outer !== "object" || !outer || !("detail" in outer)) {
    return error.message || fallback;
  }

  const inner = (outer as { detail: unknown }).detail;
  if (typeof inner === "string") {
    return inner;
  }
  if (typeof inner !== "object" || !inner || !("message" in inner)) {
    return error.message || fallback;
  }

  const payload = inner as { message?: string; blocking_floor_ids?: string[] };
  const message = payload.message ?? fallback;
  const blockingIds = payload.blocking_floor_ids ?? [];
  if (blockingIds.length === 0) {
    return message;
  }

  const labels = floors.filter((floor) => blockingIds.includes(floor.floor_id)).map((floor) => floor.label);
  return labels.length > 0 ? `${message} (${labels.join(", ")})` : message;
}

type FloorSetupChecklistProps = {
  floors: ProjectFloor[];
  processing?: boolean;
};

export function FloorSetupChecklist({ floors, processing = false }: FloorSetupChecklistProps) {
  if (floors.length <= 1) return null;

  return (
    <p className={styles.floorSetupChecklist} role="status" aria-live="polite">
      {floorSetupChecklistMessage(floors, processing)}
    </p>
  );
}

type FloorReviewSwitcherProps = {
  floors: ProjectFloor[];
  activeFloorId: string | null;
  onChange: (floorId: string) => void;
  getStatusLabel?: (floor: ProjectFloor) => string;
  globalSource?: FloorplanSourceType | null;
  showCompleteIndicator?: boolean;
};

export function FloorReviewSwitcher({
  floors,
  activeFloorId,
  onChange,
  getStatusLabel,
  globalSource = null,
  showCompleteIndicator = false,
}: FloorReviewSwitcherProps) {
  if (floors.length <= 1) return null;

  return (
    <div className={styles.floorSwitcher} role="tablist" aria-label="Floors">
      {floors.map((floor) => {
        const selected = floor.floor_id === activeFloorId;
        const status = getStatusLabel?.(floor) ?? getFloorStatusLabel(floor, globalSource);
        const complete =
          showCompleteIndicator && (floor.status === "source_configured" || floor.status === "ready_for_review");
        return (
          <button
            key={floor.floor_id}
            type="button"
            role="tab"
            aria-selected={selected}
            className={selected ? styles.floorSwitcherActive : styles.floorSwitcherItem}
            onClick={() => onChange(floor.floor_id)}
          >
            <span>
              {floor.label}
              {complete ? <span aria-hidden="true"> ✓</span> : null}
            </span>
            <small>{status}</small>
          </button>
        );
      })}
    </div>
  );
}

type TemplateFloorplanSelectorProps = {
  counts: Record<string, number>;
  candidates: TemplateCandidate[];
  coverageStatus?: "full" | "partial" | "none" | string | null;
  loading: boolean;
  searched: boolean;
  onCountsChange: (counts: Record<string, number>) => void;
  onSearch: () => void;
  onSelect: (templateId: string) => void;
};

const COUNT_FIELDS: Array<{ key: string; label: string }> = [
  { key: "dormitorios", label: "Dormitorios" },
  { key: "banos", label: "Banos" },
  { key: "cocina", label: "Cocina" },
  { key: "living_comedor", label: "Living/comedor" },
  { key: "lavadero", label: "Lavadero" },
  { key: "cochera", label: "Cochera" },
  { key: "oficina_escritorio", label: "Oficina/escritorio" },
  { key: "otros", label: "Otros" },
];

const ROOM_LEGEND_COLORS: Record<string, string> = {
  living_comedor: "#d2e8f6",
  cocina: "#ffecb3",
  dormitorio: "#d6e4ff",
  bano: "#ccf0e6",
  lavadero: "#e6dcf5",
  cochera: "#dcdcdc",
  oficina_escritorio: "#ffe0d6",
  oficina: "#ffe0d6",
  circulacion: "#f0f0f0",
  otros: "#f5e6d2",
};

function legendEntries(candidate: TemplateCandidate) {
  if (!candidate.rooms_metadata) return [];
  const seen = new Set<string>();
  const entries: Array<{ key: string; label: string; color: string }> = [];
  for (const meta of Object.values(candidate.rooms_metadata)) {
    const roomType = meta.room_type;
    if (seen.has(roomType)) continue;
    seen.add(roomType);
    entries.push({
      key: roomType,
      label: meta.label.split(" ")[0],
      color: ROOM_LEGEND_COLORS[roomType] ?? "#f8f8f8",
    });
  }
  return entries;
}

export function TemplateFloorplanSelector({
  counts,
  candidates,
  coverageStatus = null,
  loading,
  searched,
  onCountsChange,
  onSearch,
  onSelect,
}: TemplateFloorplanSelectorProps) {
  return (
    <div className={styles.templateSelector}>
      <div className={styles.templateCounts}>
        {COUNT_FIELDS.map((field) => (
          <label key={field.key}>
            <span>{field.label}</span>
            <input
              type="number"
              min={0}
              value={counts[field.key] ?? 0}
              onChange={(event) =>
                onCountsChange({ ...counts, [field.key]: Number(event.target.value) || 0 })
              }
            />
          </label>
        ))}
      </div>
            <Button type="button" variant="secondary" disabled={loading} onClick={onSearch}>
        {loading ? "Buscando..." : "Buscar ejemplos"}
      </Button>
      {searched && !loading && coverageStatus === "partial" && candidates.length > 0 ? (
        <p className={styles.muted} role="status">
          Encontramos {candidates.length} ejemplos creíbles con esos ambientes. No hay más opciones en el catálogo
          para esta combinación; podés elegir uno de estos o ajustar los números.
        </p>
      ) : null}
      {searched && !loading && candidates.length > 0 && candidates.length < 5 && coverageStatus !== "partial" ? (
        <p className={styles.muted} role="status">
          Encontramos {candidates.length} ejemplos con esos ambientes. Por ahora no hay más opciones en el
          catálogo.
        </p>
      ) : null}
      {searched && !loading && (candidates.length === 0 || coverageStatus === "none") ? (
        <p className={styles.muted} role="status">
          No hay ejemplos creíbles en el catálogo para esa combinación de ambientes. Probá ajustar dormitorios,
          baños u otros espacios, o usá otra forma de cargar el plano.
        </p>
      ) : null}
      <div className={styles.templateResults}>
        {candidates.map((candidate) => {
          const legend = legendEntries(candidate);
          return (
          <article key={candidate.template_id} className={styles.templateCard}>
            <div className={styles.templatePreviewFrame}>
              {candidate.preview_url ? (
                <img
                  src={assetUrl(candidate.preview_url)}
                  alt={candidate.label}
                  className={styles.templatePreview}
                  loading="lazy"
                />
              ) : (
                <div className={styles.templatePreviewPlaceholder} aria-hidden="true" />
              )}
            </div>
            {legend.length > 0 ? (
              <ul className={styles.templateLegend} aria-label="Leyenda de ambientes">
                {legend.map((entry) => (
                  <li key={`${candidate.template_id}-${entry.key}`}>
                    <span
                      className={styles.templateLegendSwatch}
                      style={{ backgroundColor: entry.color }}
                      aria-hidden="true"
                    />
                    <span>{entry.label}</span>
                  </li>
                ))}
              </ul>
            ) : null}
            <div className={styles.templateCardActions}>
              <Button type="button" variant="secondary" onClick={() => onSelect(candidate.template_id)}>
                Usar este ejemplo
              </Button>
            </div>
          </article>
        )})}
      </div>
    </div>
  );
}
