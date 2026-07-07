"use client";

import { useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";

import { api } from "@/lib/api";
import type {
  CanvasPreset,
  FloorplanSourceType,
  GeneratedFloorplanCandidate,
  GeneratedFloorplanFormValues,
  Project,
  ProjectFloor,
} from "@/lib/types";
import type { JourneyStep } from "@/lib/flow";
import type { SalesActor } from "@/lib/salesAuth";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";

import styles from "./Journey.module.css";
import { defaultCatalogProfiles } from "./catalogFloorProfiles";
import {
  FloorReviewSwitcher,
  FloorSetupChecklist,
  floorBatchErrorMessage,
  getFloorStatusLabel,
} from "./FloorSetupComponents";
import { GeneratedFloorplanForm } from "./GeneratedFloorplanForm";
import {
  DrawFloorplanWorkspace,
  type DrawFloorplanWorkspaceHandle,
} from "./DrawFloorplanWorkspace";
import { floorHasDrawnCanvas } from "./drawFloorplanUtils";

const MAX_UPLOAD_BYTES = 20 * 1024 * 1024;

type FloorSetupStepProps = {
  project: Project;
  actor: SalesActor | null;
  onError: (message: string | null) => void;
  onRefresh: (options?: { step?: JourneyStep }) => Promise<void>;
};

function projectAccess(project: Project, actor: SalesActor | null) {
  return { actor, entryContext: project.entry_context as "self_serve" | "assisted_sales" };
}

function messageFrom(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback;
}

function floorUploadSavedLabel(floor: ProjectFloor): string {
  return floor.active_upload?.original_filename ? `Saved: ${floor.active_upload.original_filename}` : "File saved";
}

type UploadFloorSequenceProps = {
  floors: ProjectFloor[];
  targetFloorId: string | null;
  editingFloorId: string | null;
  inputVersion: number;
  busy: boolean;
  onEditFloor: (floorId: string) => void;
  onCancelEdit: () => void;
  onUpload: (file: File, floor: ProjectFloor) => void;
  onError: (message: string | null) => void;
};

function UploadFloorSequence({
  floors,
  targetFloorId,
  editingFloorId,
  inputVersion,
  busy,
  onEditFloor,
  onCancelEdit,
  onUpload,
  onError,
}: UploadFloorSequenceProps) {
  if (!floors.length) return null;

  const configuredCount = floors.filter((floor) => floor.status !== "pending_source").length;
  const allSaved = configuredCount === floors.length;
  const targetFloor = floors.find((floor) => floor.floor_id === targetFloorId) ?? null;

  return (
    <div className={styles.uploadFloorSequence}>
      <div className={styles.uploadFloorIntro}>
        <span className={styles.toolLabel}>Floorplan files</span>
        <h3>Upload one floor at a time.</h3>
        <p className={styles.muted}>
          Start with Planta baja, save it, then choose the file for the next floor. Each saved file is kept separate.
        </p>
      </div>

      <div className={styles.uploadFloorList}>
        {floors.map((floor, index) => {
          const configured = floor.status !== "pending_source";
          const isTarget = floor.floor_id === targetFloor?.floor_id;
          const inputName = `floor-file-${floor.floor_id}`;
          const isReplacement = configured && editingFloorId === floor.floor_id;
          const waiting = !configured && !isTarget;

          return (
            <section
              aria-current={isTarget ? "step" : undefined}
              className={styles.uploadFloorCard}
              data-state={configured ? "saved" : isTarget ? "active" : "waiting"}
              key={floor.floor_id}
            >
              <div className={styles.uploadFloorCardHeader}>
                <div>
                  <span className={styles.toolLabel}>Step {index + 1} of {floors.length}</span>
                  <h4>{floor.label}</h4>
                </div>
                <strong>{configured ? "Saved" : isTarget ? "Current" : "Waiting"}</strong>
              </div>

              {configured && !isReplacement ? (
                <div className={styles.uploadFloorSaved}>
                  <span>{floorUploadSavedLabel(floor)}</span>
                  <Button type="button" variant="quiet" disabled={busy} onClick={() => onEditFloor(floor.floor_id)}>
                    Replace {floor.label} file
                  </Button>
                </div>
              ) : null}

              {isTarget ? (
                <form
                  className={styles.uploadFloorForm}
                  key={`${floor.floor_id}-${inputVersion}`}
                  onSubmit={(event: FormEvent<HTMLFormElement>) => {
                    event.preventDefault();
                    const input = event.currentTarget.elements.namedItem(inputName) as HTMLInputElement | null;
                    const file = input?.files?.[0];
                    if (!file) {
                      onError(`Choose a file for ${floor.label}.`);
                      return;
                    }
                    if (file.size > MAX_UPLOAD_BYTES) {
                      onError("The file exceeds 20 MB.");
                      return;
                    }
                    onUpload(file, floor);
                  }}
                >
                  <label className={styles.uploadFloorFileField}>
                    <span>File for {floor.label}</span>
                    <input
                      key={`${floor.floor_id}-${inputVersion}-input`}
                      name={inputName}
                      type="file"
                      accept="image/png,image/jpeg,application/pdf"
                    />
                  </label>
                  <div className={styles.actions}>
                    <Button disabled={busy} type="submit">
                      {busy
                        ? "Saving..."
                        : isReplacement
                          ? `Save replacement for ${floor.label}`
                          : `Save ${floor.label} file`}
                    </Button>
                    {isReplacement ? (
                      <Button type="button" variant="quiet" disabled={busy} onClick={onCancelEdit}>
                        Cancel replacement
                      </Button>
                    ) : null}
                  </div>
                </form>
              ) : null}

              {waiting ? (
                <p className={styles.muted}>
                  Save {floors[index - 1]?.label ?? "the previous floor"} before choosing this file.
                </p>
              ) : null}
            </section>
          );
        })}
      </div>

      {allSaved ? (
        <Alert tone="success">All floorplan files are saved. Analyze the floorplans when you are ready.</Alert>
      ) : null}
    </div>
  );
}

export function FloorSetupStep({ project, actor, onError, onRefresh }: FloorSetupStepProps) {
  const [floorCount, setFloorCount] = useState(project.floor_count > 0 ? project.floor_count : 1);
  const [globalSource, setGlobalSource] = useState<FloorplanSourceType | null>(project.global_source_type);
  const [floors, setFloors] = useState<ProjectFloor[]>(project.floors);
  const [activeFloorId, setActiveFloorId] = useState(project.active_floor_id ?? project.floors[0]?.floor_id ?? null);
  const [busy, setBusy] = useState(false);
  const [batchProcessing, setBatchProcessing] = useState(false);
  const [batchError, setBatchError] = useState<string | null>(null);
  const [searchProfiles, setSearchProfiles] = useState<GeneratedFloorplanFormValues[]>(() =>
    defaultCatalogProfiles(Math.max(project.floor_count, 1)),
  );
  const [candidates, setCandidates] = useState<GeneratedFloorplanCandidate[]>([]);
  const [coverageStatus, setCoverageStatus] = useState<"full" | "partial" | "similar" | "none" | null>(null);
  const [searching, setSearching] = useState(false);
  const [selecting, setSelecting] = useState(false);
  const [searched, setSearched] = useState(false);
  const [canvasPreset, setCanvasPreset] = useState<CanvasPreset>("medium");
  const [uploadEditFloorId, setUploadEditFloorId] = useState<string | null>(null);
  const [uploadInputVersion, setUploadInputVersion] = useState(0);
  const drawWorkspaceRef = useRef<DrawFloorplanWorkspaceHandle>(null);

  const activeFloor = useMemo(
    () => floors.find((floor) => floor.floor_id === activeFloorId) ?? floors[0] ?? null,
    [floors, activeFloorId],
  );

  const allConfigured = floors.length > 0 && floors.every((floor) => floor.status === "source_configured");
  const readyForReview = floors.length > 0 && floors.every((floor) => floor.status === "ready_for_review");
  const catalogConfigured = floors.length > 0 && floors.every((floor) => floor.status !== "pending_source");
  const hasPartialBatchProgress =
    floors.some((floor) => floor.status === "ready_for_review" || floor.status === "approved") &&
    floors.some((floor) => floor.status === "source_configured");
  const batchCtaLabel = hasPartialBatchProgress
    ? globalSource === "drawn"
      ? "Retry continuing to review"
      : "Retry analyzing floorplans"
    : globalSource === "drawn"
      ? "Continue to review the plan"
      : "Analyze floorplans";
  const showBatchCta = floors.length > 1 && (allConfigured || hasPartialBatchProgress);
  const nextUploadFloor = useMemo(
    () => (globalSource === "upload" ? floors.find((floor) => floor.status === "pending_source") ?? null : null),
    [floors, globalSource],
  );
  const uploadTargetFloor = useMemo(() => {
    if (globalSource !== "upload") return null;
    if (uploadEditFloorId) {
      return floors.find((floor) => floor.floor_id === uploadEditFloorId) ?? nextUploadFloor;
    }
    return nextUploadFloor;
  }, [floors, globalSource, nextUploadFloor, uploadEditFloorId]);

  async function ensureFloorsConfigured(count: number) {
    setBusy(true);
    onError(null);
    try {
      const response = await api.setupFloors(
        project.project_id,
        { floor_count: count, main_floor_index: 0 },
        projectAccess(project, actor),
      );
      setFloors(response.floors);
      setActiveFloorId(response.floors[0]?.floor_id ?? null);
      setUploadEditFloorId(null);
      setUploadInputVersion((current) => current + 1);
      setSearchProfiles(defaultCatalogProfiles(count));
    } catch (exc) {
      onError(messageFrom(exc, "We couldn't configure the floors."));
    } finally {
      setBusy(false);
    }
  }

  async function chooseGlobalSource(source: FloorplanSourceType) {
    if (floors.length === 0) {
      await ensureFloorsConfigured(floorCount);
    }
    setBusy(true);
    onError(null);
    try {
      const response = await api.setGlobalFloorSource(project.project_id, source, projectAccess(project, actor));
      setGlobalSource(source);
      setFloors(response.floors);
      setActiveFloorId(response.floors[0]?.floor_id ?? null);
      setUploadEditFloorId(null);
      setUploadInputVersion((current) => current + 1);
      void api.trackEvent("web_floorplan_source_selected", {
        project_id: project.project_id,
        floor_count: response.floor_count,
        source_type: source,
      });
    } catch (exc) {
      onError(messageFrom(exc, "We couldn't select the floorplan source."));
    } finally {
      setBusy(false);
    }
  }

  async function uploadForFloor(file: File, floor: ProjectFloor) {
    setBusy(true);
    onError(null);
    try {
      await api.uploadFloorplanForFloor(project.project_id, floor.floor_id, file, projectAccess(project, actor));
      await onRefresh();
      const refreshed = await api.getProject(project.project_id, projectAccess(project, actor));
      const nextPendingFloor = refreshed.floors.find((entry) => entry.status === "pending_source") ?? null;
      setFloors(refreshed.floors);
      setActiveFloorId(nextPendingFloor?.floor_id ?? floor.floor_id);
      setUploadEditFloorId(null);
      setUploadInputVersion((current) => current + 1);
      if (refreshed.floors.length === 1 && refreshed.floors[0]?.status === "ready_for_review") {
        await onRefresh({ step: "plan-validation" });
      }
    } catch (exc) {
      onError(messageFrom(exc, "We couldn't upload the floorplan."));
    } finally {
      setBusy(false);
    }
  }

  async function searchCatalog() {
    if (!floors[0]) return;
    setSearching(true);
    onError(null);
    try {
      const response = await api.searchFloorplanForFloor(
        project.project_id,
        floors[0].floor_id,
        { floor_profiles: searchProfiles },
        projectAccess(project, actor),
      );
      setCandidates(response.candidates);
      setCoverageStatus(response.coverage_status);
      setSearched(true);
      void api.trackEvent("web_catalog_search", {
        project_id: project.project_id,
        floor_count: floors.length,
        variants_returned: response.variants_returned,
        coverage_status: response.coverage_status,
      });
    } catch (exc) {
      onError(messageFrom(exc, "We couldn't search the catalog."));
    } finally {
      setSearching(false);
    }
  }

  async function selectCatalogCandidate(candidateId: string) {
    if (!floors[0]) return;
    setSelecting(true);
    onError(null);
    try {
      await api.selectGeneratedFloorplan(
        project.project_id,
        floors[0].floor_id,
        candidateId,
        projectAccess(project, actor),
      );
      void api.trackEvent("web_catalog_select", {
        project_id: project.project_id,
        floor_count: floors.length,
      });
      await onRefresh();
      const refreshed = await api.getProject(project.project_id, projectAccess(project, actor));
      const nextPendingFloor = refreshed.floors.find((entry) => entry.status === "pending_source") ?? null;
      setFloors(refreshed.floors);
      setActiveFloorId(nextPendingFloor?.floor_id ?? refreshed.floors[0]?.floor_id ?? null);
      setUploadEditFloorId(null);
      setUploadInputVersion((current) => current + 1);
      if (refreshed.floors.length === 1 && refreshed.floors[0]?.status === "ready_for_review") {
        await onRefresh({ step: "plan-validation" });
      }
    } catch (exc) {
      onError(messageFrom(exc, "We couldn't use the selected plan."));
    } finally {
      setSelecting(false);
    }
  }

  async function refreshFloors(options?: { step?: JourneyStep }) {
    const refreshed = await api.getProject(project.project_id, projectAccess(project, actor));
    setFloors(refreshed.floors);
    if (refreshed.floors.length === 1 && refreshed.floors[0]?.status === "ready_for_review") {
      await onRefresh({ step: "plan-validation" });
      return;
    }
    if (options?.step) {
      await onRefresh(options);
    }
  }

  async function handleFloorChange(nextFloorId: string) {
    if (globalSource === "drawn" && activeFloorId && activeFloorId !== nextFloorId) {
      await drawWorkspaceRef.current?.flushSave().catch(() => undefined);
    }
    setActiveFloorId(nextFloorId);
  }

  async function handleDrawFloorSaved() {
    await refreshFloors();
  }

  async function startDrawnForFloor(floor: ProjectFloor) {
    setBusy(true);
    onError(null);
    try {
      const updated = await api.createDrawnFloorplanForFloor(
        project.project_id,
        floor.floor_id,
        canvasPreset,
        projectAccess(project, actor),
      );
      setFloors((current) =>
        current.map((entry) => (entry.floor_id === updated.floor_id ? { ...entry, ...updated } : entry)),
      );
    } catch (exc) {
      onError(messageFrom(exc, "We couldn't prepare the drawing canvas."));
    } finally {
      setBusy(false);
    }
  }

  async function processBatch() {
    setBatchProcessing(true);
    setBusy(true);
    setBatchError(null);
    onError(null);
    try {
      await api.processFloorsBatch(project.project_id, projectAccess(project, actor));
      await onRefresh({ step: "plan-validation" });
    } catch (exc) {
      let refreshedFloors = floors;
      try {
        const refreshed = await api.getProject(project.project_id, projectAccess(project, actor));
        refreshedFloors = refreshed.floors;
        setFloors(refreshed.floors);
      } catch {
        // Keep local floor state if refresh fails.
      }
      const message = floorBatchErrorMessage(exc, refreshedFloors, "We couldn't process all floors.");
      setBatchError(message);
      onError(message);
    } finally {
      setBatchProcessing(false);
      setBusy(false);
    }
  }

  return (
    <section className={styles.form}>
      {floors.length === 0 ? (
        <div className={styles.toolSection}>
          <h2>How many floors does your home have?</h2>
          <div className={styles.segmented} role="radiogroup" aria-label="Number of floors">
            {[1, 2, 3].map((count) => (
              <button
                key={count}
                type="button"
                className={floorCount === count ? styles.segmentedActive : ""}
                onClick={() => setFloorCount(count)}
              >
                {count}
              </button>
            ))}
          </div>
          <Button type="button" disabled={busy} onClick={() => void ensureFloorsConfigured(floorCount)}>
            Continue
          </Button>
        </div>
      ) : null}

      {floors.length > 0 && !globalSource ? (
        <div className={styles.toolSection}>
          <h2>How do you want to add your floorplans?</h2>
          <p className={styles.muted}>
            Upload a file for each floor, draw each floor, or pick matching plans from our catalog.
          </p>
          <div className={styles.segmented} role="tablist" aria-label="Floorplan source">
            {(["upload", "drawn", "generated"] as const).map((source) => (
              <button
                key={source}
                type="button"
                role="tab"
                className={globalSource === source ? styles.segmentedActive : ""}
                onClick={() => void chooseGlobalSource(source)}
              >
                {source === "upload"
                  ? "Upload file or photo"
                  : source === "drawn"
                    ? "Draw from scratch"
                    : "Floor plan catalog"}
              </button>
            ))}
          </div>
        </div>
      ) : null}

      {floors.length > 0 && globalSource ? (
        <>
          <FloorSetupChecklist floors={floors} processing={batchProcessing} />
          {globalSource === "drawn" ? (
            <FloorReviewSwitcher
              floors={floors}
              activeFloorId={activeFloorId}
              onChange={(floorId) => void handleFloorChange(floorId)}
              globalSource={globalSource}
              getStatusLabel={(floor) => getFloorStatusLabel(floor, globalSource)}
              showCompleteIndicator
            />
          ) : null}
          {globalSource === "upload" ? (
            <UploadFloorSequence
              busy={busy}
              editingFloorId={uploadEditFloorId}
              floors={floors}
              inputVersion={uploadInputVersion}
              targetFloorId={uploadTargetFloor?.floor_id ?? null}
              onCancelEdit={() => {
                setUploadEditFloorId(null);
                setUploadInputVersion((current) => current + 1);
              }}
              onEditFloor={(floorId) => {
                setActiveFloorId(floorId);
                setUploadEditFloorId(floorId);
                setUploadInputVersion((current) => current + 1);
              }}
              onError={onError}
              onUpload={(file, floor) => void uploadForFloor(file, floor)}
            />
          ) : null}
          {globalSource === "generated" && floors.length > 1 && !allConfigured ? (
            <p className={styles.muted}>
              Enter room counts and pick a catalog plan. We&apos;ll analyze every floor together after you select one.
            </p>
          ) : null}
          {globalSource === "generated" ? (
            <GeneratedFloorplanForm
              floors={floors}
              profiles={searchProfiles}
              candidates={candidates}
              coverageStatus={coverageStatus}
              searching={searching}
              selecting={selecting}
              searched={searched}
              allFloorsConfigured={catalogConfigured}
              onProfilesChange={setSearchProfiles}
              onSearch={() => void searchCatalog()}
              onSelect={(candidateId) => void selectCatalogCandidate(candidateId)}
            />
          ) : null}
          {globalSource === "drawn" && floors.length > 1 && !allConfigured ? (
            <p className={styles.muted}>
              Draw each floor in setup. We&apos;ll continue to review once every floor has saved drawing.
            </p>
          ) : null}
          {activeFloor && globalSource === "drawn" ? (
            <>
              {!floorHasDrawnCanvas(activeFloor) ? (
                <div className={styles.toolSection}>
                  <span className={styles.toolLabel}>Canvas size for {activeFloor.label}</span>
                  <div className={styles.segmented}>
                    {(["small", "medium", "large"] as const).map((preset) => (
                      <button
                        key={preset}
                        type="button"
                        className={canvasPreset === preset ? styles.segmentedActive : ""}
                        onClick={() => setCanvasPreset(preset)}
                      >
                        {preset}
                      </button>
                    ))}
                  </div>
                  <Button type="button" disabled={busy} onClick={() => void startDrawnForFloor(activeFloor)}>
                    Draw {activeFloor.label}
                  </Button>
                </div>
              ) : (
                <DrawFloorplanWorkspace
                  ref={drawWorkspaceRef}
                  key={activeFloor.floor_id}
                  projectId={project.project_id}
                  floor={activeFloor}
                  actor={actor}
                  entryContext={project.entry_context as "self_serve" | "assisted_sales"}
                  onError={onError}
                  onFloorSaved={handleDrawFloorSaved}
                />
              )}
            </>
          ) : null}
        </>
      ) : null}

          {batchError ? <Alert tone="danger">{batchError}</Alert> : null}
          {hasPartialBatchProgress ? (
            <p className={styles.muted}>
              Some floors were analyzed successfully. Fix the remaining floor and retry batch processing.
            </p>
          ) : null}
      <div className={styles.actions}>
        {showBatchCta ? (
          <Button type="button" disabled={busy || batchProcessing} onClick={() => void processBatch()}>
            {batchProcessing ? "Analyzing your floorplans…" : batchCtaLabel}
          </Button>
        ) : null}
        {readyForReview ? (
          <Button type="button" onClick={() => void onRefresh({ step: "plan-validation" })}>
            Continue to review the plan
          </Button>
        ) : null}
      </div>
    </section>
  );
}
