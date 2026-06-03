"use client";

import { FormEvent, type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { previousStep, stepForProject, stepIndex, type JourneyStep } from "@/lib/flow";
import { formatCents } from "@/lib/money";
import type {
  ArtifactSummary,
  CheckoutSession,
  KitPriceSnapshot,
  Project,
  Proposal,
  ProposalDevice,
  Risk,
  Review,
  ReviewValidationItem,
  UUID,
} from "@/lib/types";
import { Alert, Button, Field, Loading, SelectInput, TextInput } from "@/components/ui";
import { WizardShell } from "./WizardShell";
import {
  MatrixViewport,
  deviceImageSrc,
  type MatrixCell,
  type MatrixDeviceMarker,
  type MatrixValidationCells,
} from "./MatrixViewport";
import styles from "./Journey.module.css";

type PlanJourneyProps = {
  projectId: UUID;
};

type RefreshOptions = {
  step?: JourneyStep;
};

type ReviewMode = "view" | "paint" | "main_entry" | "electric_board";
type PaintTool = "cell" | "line" | "area";
type ReviewPatch = { r: number; c: number; v: number };

type ReviewBundle = {
  grid_shape: [number, number];
  cell_size_m?: number;
  struct: number[][];
  rooms?: number[][];
  rooms_inferred?: number[][];
  struct_encoding: Record<string, string>;
};

type ApprovedReviewPayload = {
  struct_patch?: Array<Record<string, number>>;
};

type ReviewMarkers = {
  mainEntry: number[] | null;
  electricBoard: number[] | null;
};

type ReviewStage = "plan-validation" | "main-entry" | "electric-board";
type ReviewSaveState = "idle" | "saving" | "saved" | "error";

type ProposalDeviceRow = {
  key: string;
  label: string;
  typeLabel: string;
  deviceType: string;
  cell: MatrixCell;
};

type JourneyCopy = {
  title: string;
  subtitle: string;
  watermark: string;
};

const CELL_TYPES = [
  { value: 1, label: "Wall", kind: "wall" },
  { value: 2, label: "Window", kind: "window" },
  { value: 3, label: "Door", kind: "door" },
  { value: 4, label: "Inside", kind: "interior" },
  { value: 0, label: "Outside", kind: "outdoor" },
] as const;

const journeyCopy: Record<JourneyStep, JourneyCopy> = {
  qualification: {
    title: "Tell us about the home",
    subtitle: "A short intake keeps the recommendation grounded before we read the plan.",
    watermark: "PLAN / 01",
  },
  upload: {
    title: "Upload the floorplan",
    subtitle: "PNG, JPEG, or PDF. The cleaner the plan, the faster the analysis.",
    watermark: "PLAN / 02",
  },
  "plan-validation": {
    title: "Validate the detected plan",
    subtitle: "Confirm that walls, doors, windows, and zones look right before we build the kit.",
    watermark: "PLAN / 03",
  },
  "main-entry": {
    title: "Mark the main door",
    subtitle: "Show us the entrance you normally use so the keypad and access protection make sense.",
    watermark: "PLAN / 04",
  },
  "electric-board": {
    title: "Mark the electrical board",
    subtitle: "Place the electrical board or the most logical point for the alarm panel.",
    watermark: "PLAN / 05",
  },
  risk: {
    title: "Review the diagnosis",
    subtitle: "See the zones that should be protected first.",
    watermark: "PLAN / 06",
  },
  proposals: {
    title: "Review the recommended kit",
    subtitle: "Inspect the proposed devices and where they sit on the approved plan.",
    watermark: "PLAN / 07",
  },
  price: {
    title: "Confirm the price",
    subtitle: "Review the selected kit, line items, and demo checkout readiness.",
    watermark: "PLAN / 08",
  },
  checkout: {
    title: "Checkout details",
    subtitle: "Add contact and service-address details for the demo checkout.",
    watermark: "PLAN / 09",
  },
  confirmation: {
    title: "Proposal generated",
    subtitle: "The demo proposal is ready for the next commercial step.",
    watermark: "PLAN / 10",
  },
};

export function PlanJourney({ projectId }: PlanJourneyProps) {
  const [project, setProject] = useState<Project | null>(null);
  const [currentStep, setCurrentStep] = useState<JourneyStep>("qualification");
  const [snapshot, setSnapshot] = useState<KitPriceSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function refresh(options: RefreshOptions = {}) {
    const nextProject = await api.getProject(projectId);
    setProject(nextProject);
    setCurrentStep(options.step ?? stepForProject(nextProject));
  }

  useEffect(() => {
    refresh()
      .catch((exc) => setError(exc instanceof Error ? exc.message : "Could not load this plan."))
      .finally(() => setLoading(false));
  }, [projectId]);

  if (loading) {
    return (
      <main className={styles.wizardLoading}>
        <Loading label="Loading plan" />
      </main>
    );
  }

  if (!project) {
    return (
      <main className={styles.wizardLoading}>
        <Alert tone="danger">{error ?? "Plan not found."}</Alert>
      </main>
    );
  }

  const copy = journeyCopy[currentStep];

  function selectStep(step: JourneyStep) {
    if (stepIndex(step) > stepIndex(currentStep)) return;
    setError(null);
    setCurrentStep(step);
  }

  return (
    <WizardShell
      currentStep={currentStep}
      maxNavigableStep={currentStep}
      onStepSelect={selectStep}
      subtitle={copy.subtitle}
      title={copy.title}
      watermark={copy.watermark}
    >
      {error ? (
        <div className={styles.globalAlert}>
          <Alert tone="danger">{error}</Alert>
        </div>
      ) : null}
      <div className={styles.stepGrid}>
        <StepRouter
          project={project}
          step={currentStep}
          snapshot={snapshot}
          onSnapshot={setSnapshot}
          onStep={setCurrentStep}
          onError={setError}
          onRefresh={refresh}
        />
      </div>
    </WizardShell>
  );
}

function StepRouter({
  project,
  step,
  snapshot,
  onSnapshot,
  onStep,
  onError,
  onRefresh,
}: {
  project: Project;
  step: JourneyStep;
  snapshot: KitPriceSnapshot | null;
  onSnapshot: (snapshot: KitPriceSnapshot | null) => void;
  onStep: (step: JourneyStep) => void;
  onError: (message: string | null) => void;
  onRefresh: (options?: RefreshOptions) => Promise<void>;
}) {
  const common = { project, onError, onRefresh };
  const previous = previousStep(step);
  let content: ReactNode;

  if (step === "qualification") {
    content = <QualificationStep {...common} />;
  } else if (step === "upload") {
    content = <UploadStep {...common} />;
  } else if (step === "plan-validation") {
    content = <ReviewStep {...common} stage="plan-validation" onStep={onStep} />;
  } else if (step === "main-entry") {
    content = <ReviewStep {...common} stage="main-entry" onStep={onStep} />;
  } else if (step === "electric-board") {
    content = <ReviewStep {...common} stage="electric-board" onStep={onStep} />;
  } else if (step === "risk") {
    content = <RiskStep {...common} onContinue={() => onStep("proposals")} />;
  } else if (step === "proposals") {
    content = <ProposalStep {...common} />;
  } else if (step === "price") {
    content = (
      <PriceStep
        {...common}
        snapshot={snapshot}
        onSnapshot={onSnapshot}
        onContinue={() => onStep("checkout")}
      />
    );
  } else if (step === "checkout") {
    content = <CheckoutStep {...common} snapshot={snapshot} onComplete={() => onStep("confirmation")} />;
  } else {
    content = (
      <section className={[styles.commandPanel, styles.narrowPanel].join(" ")}>
        <div className={styles.formIntro}>
          <h2>Proposal generated</h2>
          <p className={styles.muted}>
            Demo checkout approved. The proposal is ready to share with the commercial team.
          </p>
        </div>
        <Alert tone="success">No real payment was processed in this demo.</Alert>
      </section>
    );
  }

  return (
    <div className={styles.stepWithBack}>
      {previous ? (
        <div className={styles.stepNavigation}>
          <Button
            type="button"
            variant="quiet"
            onClick={() => {
              onError(null);
              onStep(previous);
            }}
          >
            Go back
          </Button>
        </div>
      ) : null}
      {content}
    </div>
  );
}

function QualificationStep({ project, onError, onRefresh }: StepProps) {
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onError(null);
    const form = new FormData(event.currentTarget);
    try {
      await api.updateQualification(project.project_id, {
        property_type: form.get("property_type"),
        occupancy_type: form.get("occupancy_type"),
        objective: form.get("objective"),
        city_area: form.get("city_area"),
      });
      void api.trackEvent("web_qualification_saved", { project_id: project.project_id });
      await onRefresh();
    } catch (exc) {
      onError(messageFrom(exc, "Could not save home basics."));
    }
  }

  return (
    <section className={[styles.commandPanel, styles.narrowPanel].join(" ")}>
      <form className={styles.form} onSubmit={submit}>
        <div className={styles.formIntro}>
          <h2>Home basics</h2>
          <p className={styles.muted}>No account required. These fields help frame the recommendation.</p>
        </div>
        <div className={styles.formGrid}>
          <Field label="Property type">
            <SelectInput name="property_type" defaultValue="house">
              <option value="house">House</option>
              <option value="apartment">Apartment</option>
              <option value="small_business">Small business</option>
              <option value="other">Other</option>
            </SelectInput>
          </Field>
          <Field label="Occupancy">
            <SelectInput name="occupancy_type" defaultValue="main_residence">
              <option value="main_residence">Main residence</option>
              <option value="second_home">Second home</option>
              <option value="rental">Rental</option>
              <option value="business">Business</option>
            </SelectInput>
          </Field>
          <Field label="Primary goal">
            <SelectInput name="objective" defaultValue="prevent_intrusion">
              <option value="prevent_intrusion">Prevent intrusion</option>
              <option value="protect_family">Protect family</option>
              <option value="protect_valuables">Protect valuables</option>
              <option value="upgrade_alarm">Upgrade an alarm</option>
            </SelectInput>
          </Field>
          <Field label="City or area">
            <TextInput name="city_area" placeholder="Lisbon" />
          </Field>
        </div>
        <div className={styles.actions}>
          <Button>Continue to upload</Button>
        </div>
      </form>
    </section>
  );
}

function UploadStep({ project, onError, onRefresh }: StepProps) {
  const [file, setFile] = useState<File | null>(null);
  const [localPreviewUrl, setLocalPreviewUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const uploadPreviewArtifact = artifactFor(project, "upload_preview");
  const uploadPreviewUrl = uploadPreviewArtifact?.url ?? null;
  const previewUrl = localPreviewUrl ?? uploadPreviewUrl;
  const previewMimeType = localPreviewUrl ? file?.type ?? null : uploadPreviewArtifact?.mime_type ?? null;

  useEffect(() => {
    if (!file || (!file.type.startsWith("image/") && file.type !== "application/pdf")) {
      setLocalPreviewUrl(null);
      return;
    }

    const nextPreviewUrl = URL.createObjectURL(file);
    setLocalPreviewUrl(nextPreviewUrl);
    return () => URL.revokeObjectURL(nextPreviewUrl);
  }, [file]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) {
      onError("Choose a floorplan image or PDF first.");
      return;
    }
    setBusy(true);
    onError(null);
    try {
      const upload = await api.uploadFloorplan(project.project_id, file);
      if (!upload?.floorplan_upload_id) throw new Error("Upload did not return an ID.");
      await api.startPlannerRun(project.project_id, upload.floorplan_upload_id);
      void api.trackEvent("web_floorplan_uploaded", { project_id: project.project_id });
      await onRefresh({ step: "plan-validation" });
    } catch (exc) {
      onError(messageFrom(exc, "Upload failed. Check the file type and try again."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.uploadConsole}>
      <section className={styles.commandPanel}>
        <form className={styles.form} onSubmit={submit}>
          <div className={styles.formIntro}>
            <h2>Floorplan file</h2>
            <p className={styles.muted}>
              Upload a PNG, JPEG, or PDF floorplan so we can prepare your protection plan.
            </p>
          </div>
          <div className={styles.fileField}>
            <span className={styles.fileFieldLabel}>Floorplan file</span>
            <label className={styles.filePicker}>
              <span className={styles.filePickerButton}>Choose file</span>
              <span className={styles.filePickerName}>{file?.name ?? "No file selected"}</span>
              <input
                accept="image/png,image/jpeg,application/pdf"
                aria-label="Floorplan file"
                className={styles.fileInput}
                type="file"
                onChange={(event) => {
                  setFile(event.target.files?.[0] ?? null);
                  onError(null);
                }}
              />
            </label>
          </div>
          <div className={styles.actions}>
            <Button disabled={busy}>{busy ? "Uploading..." : "Upload and continue"}</Button>
          </div>
        </form>
      </section>
      <aside className={styles.previewPanel}>
        {previewUrl ? (
          <VisualPanel
            title={localPreviewUrl ? "Selected floorplan" : "Uploaded floorplan"}
            description={
              localPreviewUrl
                ? "This is the file that will be uploaded for analysis."
                : "This is the plan we will analyze and transform into the protection matrix."
            }
            imageUrl={previewUrl}
            mimeType={previewMimeType}
          />
        ) : (
          <UploadFloorplanGuide />
        )}
      </aside>
    </div>
  );
}

function ReviewStep({
  project,
  stage,
  onStep,
  onError,
  onRefresh,
}: StepProps & { stage: ReviewStage; onStep: (step: JourneyStep) => void }) {
  const [review, setReview] = useState<Review | null>(null);
  const [bundle, setBundle] = useState<ReviewBundle | null>(null);
  const [mode, setMode] = useState<ReviewMode>("view");
  const [paintTool, setPaintTool] = useState<PaintTool>("cell");
  const [paintValue, setPaintValue] = useState(1);
  const [patches, setPatches] = useState<ReviewPatch[]>([]);
  const [markers, setMarkers] = useState<ReviewMarkers>({ mainEntry: null, electricBoard: null });
  const [showEditor, setShowEditor] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saveState, setSaveState] = useState<ReviewSaveState>("idle");
  const lastSavedDraftRef = useRef<string | null>(null);
  const autosaveSeqRef = useRef(0);
  const sourcePlanArtifact = artifactFor(project, "upload_preview") ?? artifactFor(project, "upload");
  const sourcePlanUrl = sourcePlanArtifact?.url ?? project.active_upload?.preview_url ?? null;
  const sourcePlanMime =
    sourcePlanArtifact?.mime_type ?? (project.active_upload?.preview_url ? "image/png" : null);
  const effectiveStruct = useMemo(() => applyPatchesToStruct(bundle?.struct ?? null, patches), [bundle, patches]);
  const validationCells = useMemo(() => validationCellsFromReview(review), [review]);
  const hasBlockingErrors = Boolean(review?.validation.blocking_errors.length);
  const readyToContinue = Boolean(review?.validation.approval_allowed);
  const matrixMode: ReviewMode =
    stage === "plan-validation" ? (showEditor ? mode : "view") : mode;

  useEffect(() => {
    if (stage === "main-entry") {
      setMode("main_entry");
      return;
    }
    if (stage === "electric-board") {
      setMode("electric_board");
      return;
    }
    setMode(showEditor ? "paint" : "view");
  }, [stage, showEditor]);

  useEffect(() => {
    let cancelled = false;

    async function loadReview() {
      try {
        const nextReview = await api.getReview(project.project_id);
        if (cancelled) return;
        applyReviewSnapshot(nextReview);

        const bundleUrl = nextReview.artifacts.review_bundle_url;
        if (!bundleUrl) return;
        const response = await fetch(assetUrl(bundleUrl));
        if (!response.ok) throw new Error("Could not load review matrix.");
        const nextBundle = (await response.json()) as ReviewBundle;
        if (!cancelled) setBundle(nextBundle);
      } catch (exc) {
        if (!cancelled) onError(messageFrom(exc, "Review is not ready yet."));
      }
    }

    void loadReview();
    return () => {
      cancelled = true;
    };
  }, [project.project_id, onError]);

  useEffect(() => {
    if (!review || !bundle) return;

    const draftKey = reviewDraftKey(markers, patches);
    if (draftKey === lastSavedDraftRef.current) return;

    const requestSeq = autosaveSeqRef.current + 1;
    autosaveSeqRef.current = requestSeq;
    setSaveState("saving");

    const handle = window.setTimeout(() => {
      api
        .saveReviewMarkers(project.project_id, {
          main_entry_json: markers.mainEntry,
          electric_board_json: markers.electricBoard,
          struct_patch_json: patches,
        })
        .then((saved) => {
          if (autosaveSeqRef.current !== requestSeq) return;
          applyReviewSnapshot(saved);
          setSaveState("saved");
          onError(null);
        })
        .catch((exc) => {
          if (autosaveSeqRef.current !== requestSeq) return;
          setSaveState("error");
          onError(messageFrom(exc, "Could not save the review corrections."));
        });
    }, 550);

    return () => window.clearTimeout(handle);
  }, [project.project_id, review, bundle, markers, patches, onError]);

  function applyReviewSnapshot(nextReview: Review) {
    const nextPatches = normalizePatches(nextReview.struct_patch_json);
    lastSavedDraftRef.current = reviewDraftKey(
      {
        mainEntry: nextReview.main_entry_json,
        electricBoard: nextReview.electric_board_json,
      },
      nextPatches,
    );
    setReview(nextReview);
    setMarkers({
      mainEntry: nextReview.main_entry_json,
      electricBoard: nextReview.electric_board_json,
    });
    setPatches(nextPatches);
  }

  async function saveDraft(): Promise<Review | null> {
    if (!review) {
      onError("Review is not ready yet.");
      return null;
    }
    const requestSeq = autosaveSeqRef.current + 1;
    autosaveSeqRef.current = requestSeq;
    setBusy(true);
    setSaveState("saving");
    onError(null);
    try {
      const saved = await api.saveReviewMarkers(project.project_id, {
        main_entry_json: markers.mainEntry,
        electric_board_json: markers.electricBoard,
        struct_patch_json: patches,
      });
      if (autosaveSeqRef.current === requestSeq) {
        applyReviewSnapshot(saved);
        setSaveState("saved");
      }
      return saved;
    } catch (exc) {
      setSaveState("error");
      onError(messageFrom(exc, "Could not save the review markers."));
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function approve() {
    const saved = await saveDraft();
    if (!saved) return;
    if (!saved.validation.approval_allowed) {
      onError("Review the marked points before generating the diagnosis.");
      return;
    }

    setBusy(true);
    onError(null);
    try {
      await api.approveReview(project.project_id);
      void api.trackEvent("web_review_approved", { project_id: project.project_id });
      await onRefresh();
    } catch (exc) {
      onError(messageFrom(exc, "Review approval is blocked."));
    } finally {
      setBusy(false);
    }
  }

  function updateMarker(cell: number[]) {
    setMarkers((current) =>
      mode === "main_entry"
        ? { ...current, mainEntry: cell }
        : { ...current, electricBoard: cell },
    );
  }

  function paintCells(cells: MatrixCell[], value: number) {
    const baseStruct = bundle?.struct;
    if (!baseStruct?.length) return;

    setPatches((current) => {
      const byCell = new Map(current.map((patch) => [cellKey(patch.r, patch.c), patch]));
      for (const [row, col] of cells) {
        const originalValue = baseStruct[row]?.[col];
        if (originalValue === undefined) continue;
        const key = cellKey(row, col);
        if (originalValue === value) {
          byCell.delete(key);
        } else {
          byCell.set(key, { r: row, c: col, v: value });
        }
      }
      return Array.from(byCell.values()).sort((left, right) => left.r - right.r || left.c - right.c);
    });
  }

  function clearCorrections() {
    setPatches([]);
  }

  async function continueToMainEntry() {
    const saved = await saveDraft();
    if (saved) onStep("main-entry");
  }

  async function continueToElectricBoard() {
    const saved = await saveDraft();
    if (saved) onStep("electric-board");
  }

  const stageCopy =
    stage === "plan-validation"
      ? {
          badge: "Plan check",
          heading: "Check that the detected plan matches your home.",
          body:
            "If a wall, door, window, or area looks wrong, adjust it before we generate the recommendation.",
          status: patches.length ? `${patches.length} plan adjustments saved` : "Ready to review",
          matrixTitle: showEditor ? "Adjust detected plan" : "Detected plan",
          matrixHelp: showEditor ? instructionForMode(matrixMode, paintTool) : "Compare the detected plan with the original.",
        }
      : stage === "main-entry"
        ? {
            badge: "Main door",
            heading: "Mark the door you normally use to enter the home.",
            body:
              "We use it to place the keypad, outdoor siren, and main access protection correctly.",
            status: markers.mainEntry ? `Main door marked: ${formatCell(markers.mainEntry)}` : "Main door not marked yet",
            matrixTitle: "Main door",
            matrixHelp: "Click the main entrance door on the plan.",
          }
        : {
            badge: "Panel",
            heading: "Mark where the electrical board is.",
            body:
              "If you are not sure, choose the most logical point to install the alarm panel.",
            status: markers.electricBoard
              ? `Electrical board marked: ${formatCell(markers.electricBoard)}`
              : "Electrical board not marked yet",
            matrixTitle: "Electrical board",
            matrixHelp: "Click inside the area where the alarm panel should be installed.",
          };

  return (
    <div className={styles.reviewLayout}>
      <div className={styles.reviewHeader}>
        <div>
          <span className={styles.stepBadge}>{stageCopy.badge}</span>
          <h2>{stageCopy.heading}</h2>
          <p className={styles.muted}>{stageCopy.body}</p>
        </div>
        <div className={readyToContinue ? styles.reviewStatusGood : styles.reviewStatusNeedsWork}>
          <strong>{readyToContinue ? "Plan ready" : "Review in progress"}</strong>
          <span>{hasBlockingErrors ? "Some plan points need correction." : stageCopy.status}</span>
        </div>
      </div>

      <div className={styles.reviewWorkspace}>
        <div className={styles.reviewCompare}>
          <section className={styles.reviewVisualCard}>
            <div className={styles.reviewVisualHeader}>
              <span>{stageCopy.matrixTitle}</span>
              <small>{stageCopy.matrixHelp}</small>
            </div>
            <MatrixViewport
              struct={effectiveStruct}
              rooms={bundle?.rooms ?? null}
              roomsInferred={bundle?.rooms_inferred ?? null}
              validationCells={validationCells}
              mode={matrixMode}
              paintTool={paintTool}
              paintValue={paintValue}
              mainEntry={markers.mainEntry}
              electricBoard={markers.electricBoard}
              ariaLabel="Detected floorplan"
              emptyLabel="Loading the detected floorplan..."
              onPick={updateMarker}
              onPaint={paintCells}
            />
          </section>

          <section className={styles.reviewVisualCard}>
            <div className={styles.reviewVisualHeader}>
              <span>Original floorplan</span>
              <small>Same scale area for easy comparison</small>
            </div>
            <FloorplanReference imageUrl={sourcePlanUrl} mimeType={sourcePlanMime} />
          </section>
        </div>

        <aside className={styles.reviewTools}>
          {stage === "plan-validation" ? (
            <>
              <div>
                <h3>Does the detected plan match your home?</h3>
                <p className={styles.muted}>
                  If something does not match, turn on adjustments and mark what should be a wall, window, door,
                  inside area, or outside area.
                </p>
              </div>
              <div className={styles.actions}>
                <Button type="button" onClick={() => void continueToMainEntry()} disabled={busy || !review}>
                  {busy ? "Saving..." : "Confirm plan and continue"}
                </Button>
                <Button
                  type="button"
                  variant="quiet"
                  onClick={() => setShowEditor((current) => !current)}
                >
                  {showEditor ? "Hide adjustments" : "Adjust detected plan"}
                </Button>
              </div>
              {showEditor ? (
                <>
                  <div className={styles.toolSection}>
                    <span className={styles.toolLabel}>Adjustment size</span>
                    <div className={styles.segmented}>
                      <button
                        className={mode === "paint" && paintTool === "cell" ? styles.segmentedActive : ""}
                        type="button"
                        onClick={() => {
                          setMode("paint");
                          setPaintTool("cell");
                        }}
                      >
                        One point
                      </button>
                      <button
                        className={mode === "paint" && paintTool === "line" ? styles.segmentedActive : ""}
                        type="button"
                        onClick={() => {
                          setMode("paint");
                          setPaintTool("line");
                        }}
                      >
                        One line
                      </button>
                      <button
                        className={mode === "paint" && paintTool === "area" ? styles.segmentedActive : ""}
                        type="button"
                        onClick={() => {
                          setMode("paint");
                          setPaintTool("area");
                        }}
                      >
                        One area
                      </button>
                    </div>
                  </div>
                  <div className={styles.toolSection}>
                    <span className={styles.toolLabel}>Mark as</span>
                    <div className={styles.paintPalette}>
                      {CELL_TYPES.map((cellType) => (
                        <button
                          className={paintValue === cellType.value && mode === "paint" ? styles.paintPaletteActive : ""}
                          data-cell={cellType.kind}
                          key={cellType.value}
                          type="button"
                          onClick={() => {
                            setMode("paint");
                            setPaintValue(cellType.value);
                          }}
                        >
                          <i />
                          {cellType.label}
                        </button>
                      ))}
                    </div>
                  </div>
                </>
              ) : null}
              <div className={styles.correctionSummary}>
                <strong>{patches.length}</strong>
                <span>{patches.length === 1 ? "adjustment made" : "adjustments made"}</span>
                <small className={styles.reviewSaveState} data-state={saveState}>
                  {reviewSaveStateLabel(saveState)}
                </small>
                <button type="button" onClick={clearCorrections} disabled={!patches.length}>
                  Clear adjustments
                </button>
              </div>
              <ReviewProblemList review={review} />
            </>
          ) : stage === "main-entry" ? (
            <>
              <div>
                <h3>Main door</h3>
                <p className={styles.muted}>
                  Click the main entrance door. If you cannot select it, go back and mark that area as a door.
                </p>
              </div>
              <ul className={styles.markerList}>
                <li>
                  <span className={styles.markerDot} data-kind="main" />
                  Main door: {formatCell(markers.mainEntry)}
                </li>
              </ul>
              <div className={styles.actions}>
                <Button type="button" onClick={() => void continueToElectricBoard()} disabled={busy || !markers.mainEntry}>
                  {busy ? "Saving..." : "Confirm main door and continue"}
                </Button>
              </div>
            </>
          ) : (
            <>
              <div>
                <h3>Electrical board</h3>
                <p className={styles.muted}>
                  Mark the electrical board or the most logical point to install the alarm panel.
                </p>
              </div>
              <ul className={styles.markerList}>
                <li>
                  <span className={styles.markerDot} data-kind="board" />
                  Electrical board: {formatCell(markers.electricBoard)}
                </li>
              </ul>
              <div className={styles.actions}>
                <Button type="button" onClick={approve} disabled={busy || !markers.electricBoard || !review}>
                  {busy ? "Generating..." : "Confirm board and view diagnosis"}
                </Button>
              </div>
            </>
          )}
        </aside>
      </div>

      {hasBlockingErrors ? (
        <Alert tone="danger">Some plan points need correction before generating the recommendation.</Alert>
      ) : null}
    </div>
  );
}

function RiskStep({
  project,
  onError,
  onContinue,
}: StepProps & { onContinue: () => void }) {
  const [risk, setRisk] = useState<Risk | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function loadRisk() {
      setBusy(true);
      onError(null);
      try {
        const nextRisk = await api.generateRisk(project.project_id, { regenerate: true });
        if (cancelled) return;
        setRisk(nextRisk);
        void api.trackEvent("web_risk_generated", { project_id: project.project_id });
      } catch (exc) {
        if (!cancelled) onError(messageFrom(exc, "Could not generate the diagnosis."));
      } finally {
        if (!cancelled) setBusy(false);
      }
    }

    void loadRisk();
    return () => {
      cancelled = true;
    };
  }, [project.project_id, onError]);

  return (
    <div className={styles.riskLayout}>
      <div className={styles.riskWorkspace}>
        <section className={styles.reviewVisualCard}>
          <div className={styles.reviewVisualHeader}>
            <span>Baseline risk overlay</span>
            <small>{busy ? "Generating map" : risk ? "Ready" : "Waiting"}</small>
          </div>
          {risk?.risk_overlay_url ? (
            <VisualPanel
              title="Baseline risk overlay"
              description="Red areas are the zones that need the most attention."
              imageUrl={risk.risk_overlay_url}
            />
          ) : (
            <div className={styles.matrixEmpty}>{busy ? "Building risk map..." : "Risk map is not ready yet."}</div>
          )}
        </section>
        <aside className={styles.reviewTools}>
          <div>
            <h3>Diagnosis</h3>
            <p className={styles.muted}>{risk?.summary_text ?? "Preparing the risk diagnosis..."}</p>
          </div>
          {risk?.details.length ? (
            <ul className={styles.list}>
              {risk.details.slice(0, 3).map((detail) => (
                <li key={detail}>{detail}</li>
              ))}
            </ul>
          ) : null}
          <div className={styles.riskLegend}>
            <span><i data-risk="high" /> Highest exposure</span>
            <span><i data-risk="medium" /> Medium exposure</span>
            <span><span className={styles.markerDot} data-kind="main" /> Main entrance</span>
            <span><span className={styles.markerDot} data-kind="board" /> Electrical board</span>
          </div>
          <div className={styles.actions}>
            <Button type="button" onClick={onContinue} disabled={!risk}>
              View protection plan
            </Button>
          </div>
        </aside>
      </div>
    </div>
  );
}

function ProposalStep({ project, onError, onRefresh }: StepProps) {
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [bundle, setBundle] = useState<ReviewBundle | null>(null);
  const [approvedPatches, setApprovedPatches] = useState<ReviewPatch[]>([]);
  const [previewProposalId, setPreviewProposalId] = useState<UUID | null>(project.selected_proposal_id);
  const [highlightedDeviceKey, setHighlightedDeviceKey] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [selecting, setSelecting] = useState(false);
  const reviewBundleUrl = artifactUrlFor(project, "review_bundle");
  const reviewApprovedUrl = artifactUrlFor(project, "review_approved");

  function applyProposals(nextProposals: Proposal[]) {
    setProposals(nextProposals);
    setPreviewProposalId((current) => {
      if (current && nextProposals.some((proposal) => proposal.proposal_id === current)) return current;

      return (
        nextProposals.find((proposal) => proposal.is_selected)?.proposal_id ??
        nextProposals.find((proposal) => proposal.is_recommended)?.proposal_id ??
        nextProposals[0]?.proposal_id ??
        null
      );
    });
  }

  useEffect(() => {
    let cancelled = false;

    async function loadProposals() {
      setBusy(true);
      onError(null);
      try {
        const generated = await api.generateProposals(project.project_id);
        if (!cancelled) applyProposals(generated.proposals);
      } catch (exc) {
        if (!cancelled) onError(messageFrom(exc, "Could not load proposals."));
      } finally {
        if (!cancelled) setBusy(false);
      }
    }

    void loadProposals();
    return () => {
      cancelled = true;
    };
  }, [project.project_id, onError]);

  useEffect(() => {
    let cancelled = false;

    async function loadBundle() {
      if (!reviewBundleUrl) {
        setBundle(null);
        setApprovedPatches([]);
        return;
      }

      try {
        const response = await fetch(assetUrl(reviewBundleUrl));
        if (!response.ok) throw new Error("Could not load approved matrix.");
        const nextBundle = (await response.json()) as ReviewBundle;
        if (!cancelled) setBundle(nextBundle);

        if (!reviewApprovedUrl) {
          if (!cancelled) setApprovedPatches([]);
          return;
        }

        try {
          const approvedResponse = await fetch(assetUrl(reviewApprovedUrl));
          if (!approvedResponse.ok) throw new Error("Could not load approved corrections.");
          const approved = (await approvedResponse.json()) as ApprovedReviewPayload;
          if (!cancelled) setApprovedPatches(normalizePatches(approved.struct_patch ?? []));
        } catch {
          if (!cancelled) setApprovedPatches([]);
        }
      } catch {
        if (!cancelled) {
          setBundle(null);
          setApprovedPatches([]);
        }
      }
    }

    void loadBundle();
    return () => {
      cancelled = true;
    };
  }, [reviewBundleUrl, reviewApprovedUrl]);

  const previewProposal = proposals.find((proposal) => proposal.proposal_id === previewProposalId) ?? null;
  const correctedStruct = useMemo(
    () => applyPatchesToStruct(bundle?.struct ?? null, approvedPatches),
    [bundle, approvedPatches],
  );
  const deviceRows = useMemo(() => (previewProposal ? proposalDeviceRows(previewProposal) : []), [previewProposal]);
  const highlightedDevice = deviceRows.find((device) => device.key === highlightedDeviceKey) ?? null;
  const viewportDevices = useMemo<MatrixDeviceMarker[]>(
    () =>
      deviceRows.map((device) => ({
        key: device.key,
        label: device.label,
        typeLabel: device.typeLabel,
        deviceType: device.deviceType,
        cell: device.cell,
      })),
    [deviceRows],
  );

  useEffect(() => {
    setHighlightedDeviceKey(null);
  }, [previewProposalId]);

  async function select(proposal: Proposal) {
    onError(null);
    setSelecting(true);
    try {
      await api.selectProposal(project.project_id, proposal.proposal_id);
      void api.trackEvent("web_proposal_selected", {
        project_id: project.project_id,
        security_level: proposal.security_level,
      });
      await onRefresh();
    } catch (exc) {
      onError(messageFrom(exc, "Could not select proposal."));
    } finally {
      setSelecting(false);
    }
  }

  return (
    <div className={styles.proposalLayout}>
      {busy && !proposals.length ? (
        <div className={styles.matrixEmpty}>Building protection maps...</div>
      ) : null}
      {proposals.length ? (
        <div className={styles.proposalWorkspace}>
          <figure className={styles.proposalPreview}>
            <figcaption>
              <strong>
                {previewProposal?.label ?? "Protection layout"}
                {previewProposal?.is_recommended ? " (recommended)" : ""}
              </strong>
              <span>{previewProposal?.positioning_text ?? "Device placement on the approved floorplan matrix."}</span>
            </figcaption>
            {correctedStruct ? (
              <MatrixViewport
                struct={correctedStruct}
                rooms={bundle?.rooms ?? null}
                roomsInferred={bundle?.rooms_inferred ?? null}
                devices={viewportDevices}
                activeDeviceKey={highlightedDeviceKey}
                mode="view"
                ariaLabel={`${previewProposal?.label ?? "Protection"} device placement matrix`}
                emptyLabel="Loading the approved floorplan matrix..."
                onDeviceSelect={(key) => setHighlightedDeviceKey((current) => (current === key ? null : key))}
              />
            ) : previewProposal?.overlay_url ? (
              <div className={styles.proposalImageStage}>
                <img alt={`${previewProposal.label} device placement`} src={assetUrl(previewProposal.overlay_url)} />
                {highlightedDevice && previewProposal.grid_h > 0 && previewProposal.grid_w > 0 ? (
                  <span
                    aria-hidden="true"
                    className={styles.proposalDeviceMarker}
                    style={{
                      left: `${((highlightedDevice.cell[1] + 0.5) / previewProposal.grid_w) * 100}%`,
                      top: `${((highlightedDevice.cell[0] + 0.5) / previewProposal.grid_h) * 100}%`,
                    }}
                  />
                ) : null}
              </div>
            ) : (
              <div className={styles.proposalPreviewEmpty}>Protection map unavailable for this level.</div>
            )}
            <div className={styles.proposalDeviceList}>
              <div>
                <strong>Devices on this floorplan</strong>
                <span>Click a device to show the red circle on the map.</span>
              </div>
              {deviceRows.length ? (
                deviceRows.map((device) => {
                  const active = highlightedDeviceKey === device.key;

                  return (
                    <div className={styles.proposalDeviceRow} key={device.key}>
                      <img
                        alt=""
                        aria-hidden="true"
                        className={styles.proposalDeviceThumb}
                        src={deviceImageSrc(device.deviceType)}
                      />
                      <span>
                        <strong>{device.label}</strong>
                        <small>
                          {device.typeLabel} · ({device.cell[0]}, {device.cell[1]})
                        </small>
                      </span>
                      <Button
                        type="button"
                        variant={active ? "secondary" : "quiet"}
                        aria-pressed={active}
                        onClick={() => setHighlightedDeviceKey(active ? null : device.key)}
                      >
                        {active ? "Hide circle" : "Show on floorplan"}
                      </Button>
                    </div>
                  );
                })
              ) : (
                <p className={styles.muted}>This proposal does not include device coordinates yet.</p>
              )}
            </div>
          </figure>

          <aside className={styles.reviewTools}>
            <div>
              <h3>Protection</h3>
              <p className={styles.muted}>
                Compare each option directly on the approved matrix. The icons show the recommended device placement.
              </p>
            </div>
            <Field label="Protection level">
              <SelectInput
                value={previewProposalId ?? ""}
                onChange={(event) => setPreviewProposalId(event.currentTarget.value)}
              >
                {proposals.map((proposal) => (
                  <option key={proposal.proposal_id} value={proposal.proposal_id}>
                    {proposal.label}
                    {proposal.is_recommended ? " (recommended)" : ""}
                  </option>
                ))}
              </SelectInput>
            </Field>
            <p className={styles.muted}>
              {previewProposal?.simple_explanation ?? previewProposal?.summary_text ?? "Choose a protection level."}
            </p>
            <div className={styles.deviceSummary}>
              <strong>{previewProposal?.total_devices ?? 0} devices</strong>
              {previewProposal
                ? Object.entries(previewProposal.device_counts).map(([deviceType, count]) => (
                    <span key={deviceType}>
                      {deviceType.replaceAll("_", " ")}: {count}
                    </span>
                  ))
                : null}
            </div>
            <Button
              type="button"
              onClick={() => previewProposal && select(previewProposal)}
              disabled={!previewProposal || selecting}
            >
              {selecting ? "Selecting..." : `Select ${previewProposal?.label ?? "protection"}`}
            </Button>
          </aside>
        </div>
      ) : !busy ? (
        <div className={styles.matrixEmpty}>No protection plans are ready yet.</div>
      ) : null}
    </div>
  );
}

function PriceStep({
  project,
  snapshot,
  onSnapshot,
  onContinue,
  onError,
}: StepProps & {
  snapshot: KitPriceSnapshot | null;
  onSnapshot: (snapshot: KitPriceSnapshot | null) => void;
  onContinue: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [selectedProposal, setSelectedProposal] = useState<Proposal | null>(null);
  const [bundle, setBundle] = useState<ReviewBundle | null>(null);
  const [approvedPatches, setApprovedPatches] = useState<ReviewPatch[]>([]);
  const [bundleLoading, setBundleLoading] = useState(false);
  const reviewBundleUrl = artifactUrlFor(project, "review_bundle");
  const reviewApprovedUrl = artifactUrlFor(project, "review_approved");

  useEffect(() => {
    if (!project.selected_proposal_id) return;
    api
      .listProposals(project.project_id)
      .then((response) => {
        setSelectedProposal(
          response.proposals.find((proposal) => proposal.proposal_id === project.selected_proposal_id) ?? null,
        );
      })
      .catch(() => setSelectedProposal(null));
  }, [project.project_id, project.selected_proposal_id]);

  useEffect(() => {
    let cancelled = false;

    async function loadBundle() {
      if (!reviewBundleUrl) {
        setBundle(null);
        setApprovedPatches([]);
        setBundleLoading(false);
        return;
      }

      setBundleLoading(true);
      try {
        const response = await fetch(assetUrl(reviewBundleUrl));
        if (!response.ok) throw new Error("Could not load approved matrix.");
        const nextBundle = (await response.json()) as ReviewBundle;
        if (!cancelled) setBundle(nextBundle);

        if (!reviewApprovedUrl) {
          if (!cancelled) setApprovedPatches([]);
          return;
        }

        try {
          const approvedResponse = await fetch(assetUrl(reviewApprovedUrl));
          if (!approvedResponse.ok) throw new Error("Could not load approved corrections.");
          const approved = (await approvedResponse.json()) as ApprovedReviewPayload;
          if (!cancelled) setApprovedPatches(normalizePatches(approved.struct_patch ?? []));
        } catch {
          if (!cancelled) setApprovedPatches([]);
        }
      } catch {
        if (!cancelled) {
          setBundle(null);
          setApprovedPatches([]);
        }
      } finally {
        if (!cancelled) setBundleLoading(false);
      }
    }

    void loadBundle();
    return () => {
      cancelled = true;
    };
  }, [reviewBundleUrl, reviewApprovedUrl]);

  const correctedStruct = useMemo(
    () => applyPatchesToStruct(bundle?.struct ?? null, approvedPatches),
    [bundle, approvedPatches],
  );
  const deviceRows = useMemo(() => (selectedProposal ? proposalDeviceRows(selectedProposal) : []), [selectedProposal]);
  const viewportDevices = useMemo<MatrixDeviceMarker[]>(
    () =>
      deviceRows.map((device) => ({
        key: device.key,
        label: device.label,
        typeLabel: device.typeLabel,
        deviceType: device.deviceType,
        cell: device.cell,
      })),
    [deviceRows],
  );

  useEffect(() => {
    let cancelled = false;

    async function createPrice() {
      if (!project.selected_proposal_id) {
        onError("Select a proposal before pricing.");
        return;
      }
      if (snapshot?.proposal_id === project.selected_proposal_id) return;

      setBusy(true);
      onError(null);
      try {
        const nextSnapshot = await api.createKitPriceSnapshot(project.project_id, project.selected_proposal_id);
        if (cancelled) return;
        onSnapshot(nextSnapshot);
        void api.trackEvent("web_price_snapshot_viewed", { project_id: project.project_id });
      } catch (exc) {
        if (!cancelled) onError(messageFrom(exc, "Could not create final kit price."));
      } finally {
        if (!cancelled) setBusy(false);
      }
    }

    void createPrice();
    return () => {
      cancelled = true;
    };
  }, [project.project_id, project.selected_proposal_id, snapshot?.proposal_id, onError, onSnapshot]);

  return (
    <div className={styles.priceWorkspace}>
      <section className={styles.reviewVisualCard}>
        <div className={styles.reviewVisualHeader}>
          <span>{selectedProposal ? `${selectedProposal.label} device placement` : "Selected protection layout"}</span>
          <small>{bundleLoading ? "Loading matrix" : "Price source"}</small>
        </div>
        {selectedProposal ? (
          <figure className={styles.proposalPreview}>
            <figcaption>
              <strong>{selectedProposal.label} device placement</strong>
              <span>This is the selected protection layout that the price is based on.</span>
            </figcaption>
            {correctedStruct ? (
              <MatrixViewport
                struct={correctedStruct}
                rooms={bundle?.rooms ?? null}
                roomsInferred={bundle?.rooms_inferred ?? null}
                devices={viewportDevices}
                mode="view"
                ariaLabel={`${selectedProposal.label} device placement matrix`}
                emptyLabel="Loading the approved floorplan matrix..."
              />
            ) : reviewBundleUrl ? (
              <div className={styles.proposalPreviewEmpty}>
                {bundleLoading ? "Loading the approved floorplan matrix..." : "Approved protection layout unavailable."}
              </div>
            ) : selectedProposal.overlay_url ? (
              <div className={styles.proposalImageStage}>
                <img alt={`${selectedProposal.label} device placement`} src={assetUrl(selectedProposal.overlay_url)} />
              </div>
            ) : (
              <div className={styles.proposalPreviewEmpty}>Selected protection layout unavailable.</div>
            )}
          </figure>
        ) : (
          <div className={styles.matrixEmpty}>Selected protection layout will appear here.</div>
        )}
      </section>
      <aside className={[styles.reviewTools, styles.pricePanel].join(" ")}>
        <div>
          <h3>Final kit price</h3>
          <p className={styles.muted}>Review the final kit price before checkout.</p>
        </div>
        {busy && !snapshot ? <div className={styles.matrixEmpty}>Creating final price...</div> : null}
        {snapshot ? (
          <div className={styles.priceGrid}>
            {snapshot.line_items.map((item) => (
              <div className={styles.priceRow} key={item.sku}>
                <span>
                  {item.name} x {item.quantity}
                </span>
                <strong>{formatCents(item.subtotal_cents, snapshot.currency)}</strong>
              </div>
            ))}
            <div className={styles.total}>
              <span>Total</span>
              <span>{formatCents(snapshot.total_cents, snapshot.currency)}</span>
            </div>
            {!snapshot.checkout_available ? <Alert tone="danger">{snapshot.blocking_reason}</Alert> : null}
            <div className={styles.actions}>
              <Button onClick={onContinue} disabled={!snapshot.checkout_available}>
                Continue to checkout
              </Button>
            </div>
          </div>
        ) : null}
      </aside>
    </div>
  );
}

function CheckoutStep({
  project,
  snapshot,
  onError,
  onComplete,
}: StepProps & { snapshot: KitPriceSnapshot | null; onComplete: () => void }) {
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!snapshot) {
      onError("Create a valid price before checkout.");
      return;
    }
    setBusy(true);
    onError(null);
    const form = new FormData(event.currentTarget);
    try {
      const checkout = await api.createCheckoutSession(project.project_id, snapshot.kit_price_snapshot_id, {
        customer: {
          full_name: String(form.get("full_name") ?? ""),
          email: String(form.get("email") ?? ""),
          phone: String(form.get("phone") ?? ""),
        },
        property: {
          address_line1: String(form.get("address_line1") ?? ""),
          city: String(form.get("city") ?? ""),
          postal_code: String(form.get("postal_code") ?? ""),
          country: String(form.get("country") ?? ""),
        },
      });
      void api.trackEvent("web_checkout_started", { project_id: project.project_id });
      if (checkout.checkout_url.startsWith("manual://")) {
        onComplete();
      } else {
        window.location.assign(checkoutRedirectUrl(checkout));
      }
    } catch (exc) {
      onError(messageFrom(exc, "Could not create checkout session."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.checkoutWorkspace}>
      <section className={styles.commandPanel}>
        <form className={styles.form} onSubmit={submit}>
          <div className={styles.formIntro}>
            <h2>Demo checkout</h2>
            <p className={styles.muted}>
              Enter contact and service-address details. This demo simulates approval and does not charge a card.
            </p>
          </div>
          <Alert tone="info">Demo mode: no real payment will be processed.</Alert>
          <div className={styles.formGrid}>
            <Field label="Full name">
              <TextInput name="full_name" required />
            </Field>
            <Field label="Email">
              <TextInput name="email" required type="email" />
            </Field>
            <Field label="Phone">
              <TextInput name="phone" />
            </Field>
            <Field label="Service address">
              <TextInput name="address_line1" required />
            </Field>
            <Field label="City">
              <TextInput name="city" />
            </Field>
            <Field label="Postal code">
              <TextInput name="postal_code" />
            </Field>
            <Field label="Country">
              <TextInput name="country" defaultValue="PT" />
            </Field>
          </div>
          <div className={styles.actions}>
            <Button disabled={busy || !snapshot}>{busy ? "Simulating..." : "Simulate approved payment"}</Button>
          </div>
        </form>
      </section>
      <aside className={[styles.reviewTools, styles.checkoutMockPanel].join(" ")}>
        <div>
          <h3>Payment mockup</h3>
          <p className={styles.muted}>This panel represents the card payment step that will be connected later.</p>
        </div>
        <div className={styles.mockCard} aria-hidden="true">
          <span className={styles.mockCardStripe} />
          <span className={styles.mockCardDots}>
            <i />
            <i />
            <i />
            <i />
          </span>
          <strong>DEMO CARD</strong>
        </div>
        <div className={styles.total}>
          <span>Total demo</span>
          <span>{snapshot ? formatCents(snapshot.total_cents, snapshot.currency) : "-"}</span>
        </div>
      </aside>
    </div>
  );
}

const FLOORPLAN_GUIDE_EXAMPLES = [
  {
    slug: "suitable",
    title: "Good example",
    description: "Clear top-down plan with readable walls, doors, and room layout.",
    tone: "good",
  },
  {
    slug: "not-suitable-1",
    title: "Avoid this",
    description: "Low contrast, clutter, or unclear boundaries make analysis unreliable.",
    tone: "bad",
  },
  {
    slug: "not-suitable-2",
    title: "Avoid this",
    description: "Cropped, angled, or decorative plans are hard to convert accurately.",
    tone: "bad",
  },
] as const;

function UploadFloorplanGuide() {
  const goodExample = FLOORPLAN_GUIDE_EXAMPLES.find((example) => example.tone === "good");
  const badExamples = FLOORPLAN_GUIDE_EXAMPLES.filter((example) => example.tone === "bad");

  return (
    <section className={styles.uploadGuide} aria-labelledby="upload-floorplan-guide-title">
      <div className={styles.uploadGuideIntro}>
        <h3 id="upload-floorplan-guide-title">What to upload</h3>
        <p className={styles.muted}>
          Use a clean architectural floorplan. The examples below show what works and what slows the review.
        </p>
      </div>
      {goodExample ? (
        <figure className={styles.uploadGuideCard} data-tone="good">
          <div className={styles.uploadGuideImageFrame}>
            <img alt={goodExample.title} src={`/floorplan-guide/${goodExample.slug}`} />
          </div>
          <figcaption>
            <strong>{goodExample.title}</strong>
            <span>{goodExample.description}</span>
          </figcaption>
        </figure>
      ) : null}
      <div className={styles.uploadGuideBadGrid}>
        {badExamples.map((example) => (
          <figure className={styles.uploadGuideCard} data-tone="bad" key={example.slug}>
            <div className={styles.uploadGuideImageFrame}>
              <img alt={example.title} src={`/floorplan-guide/${example.slug}`} />
            </div>
            <figcaption>
              <strong>{example.title}</strong>
              <span>{example.description}</span>
            </figcaption>
          </figure>
        ))}
      </div>
    </section>
  );
}

function VisualPanel({
  title,
  description,
  imageUrl,
  mimeType = null,
}: {
  title: string;
  description: string;
  imageUrl: string;
  mimeType?: string | null;
}) {
  const url = assetUrl(imageUrl);
  const isPdf = mimeType === "application/pdf" || /\.pdf($|\?)/i.test(imageUrl);

  return (
    <figure className={styles.visualPanel}>
      {isPdf ? <iframe title={title} src={url} /> : <img alt={title} src={url} />}
      <figcaption>
        <strong>{title}</strong>
        <span>{description}</span>
      </figcaption>
    </figure>
  );
}

function FloorplanReference({ imageUrl, mimeType }: { imageUrl: string | null; mimeType: string | null }) {
  if (!imageUrl) {
    return (
      <div className={styles.reviewPlanFrame}>
        <div className={styles.reviewPlanMissing}>Upload preview unavailable.</div>
      </div>
    );
  }

  const url = assetUrl(imageUrl);
  const isPdf = mimeType === "application/pdf" || /\.pdf($|\?)/i.test(imageUrl);

  return (
    <div className={styles.reviewPlanFrame}>
      {isPdf ? (
        <iframe title="Uploaded floorplan reference" src={url} />
      ) : (
        <img alt="Uploaded floorplan reference" src={url} />
      )}
    </div>
  );
}

function ReviewProblemList({ review }: { review: Review | null }) {
  const validation = review?.validation;
  const checklist = validation?.checklist ?? [];
  const blockingErrors = validation?.blocking_errors ?? [];
  const warnings = validation?.warnings ?? [];
  const errorCells = normalizeMatrixCells(validation?.error_cells);
  const warningShortCells = normalizeMatrixCells(validation?.warning_short_cells);
  const warningLongCells = normalizeMatrixCells(validation?.warning_long_cells);
  const hasProblems = blockingErrors.length > 0 || warnings.length > 0 || errorCells.length > 0;

  return (
    <section className={styles.reviewProblemPanel}>
      <div>
        <span className={styles.toolLabel}>Floorplan checks</span>
        <strong>{hasProblems ? "Problems to correct" : "No blocking plan problems"}</strong>
      </div>
      {blockingErrors.length ? (
        <ul className={styles.reviewProblemMessages}>
          {blockingErrors.map((message) => (
            <li key={message}>{message}</li>
          ))}
        </ul>
      ) : (
        <p className={styles.muted}>
          The detected plan passes the blocking checks. Review warnings if any highlighted areas remain.
        </p>
      )}
      {checklist.length ? (
        <ul className={styles.reviewChecklist}>
          {checklist.map((item) => (
            <li className={item.ok ? styles.reviewChecklistOk : styles.reviewChecklistBad} key={item.id}>
              <span aria-hidden="true" />
              <span>{reviewValidationText(item)}</span>
            </li>
          ))}
        </ul>
      ) : null}
      <div className={styles.reviewCellGroups}>
        <span>
          <strong>Must fix:</strong> {coordsPreview(errorCells)}
        </span>
        <span>
          <strong>Check openings:</strong> {coordsPreview(warningShortCells)}
        </span>
        <span>
          <strong>Check nearby walls:</strong> {coordsPreview(warningLongCells)}
        </span>
      </div>
      {warnings.length ? (
        <ul className={styles.reviewWarningList}>
          {warnings.map((message) => (
            <li key={message}>{message}</li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

type StepProps = {
  project: Project;
  onError: (message: string | null) => void;
  onRefresh: (options?: RefreshOptions) => Promise<void>;
};

function artifactFor(project: Project, kind: string): ArtifactSummary | null {
  return project.available_artifacts.find((artifact) => artifact.kind === kind) ?? null;
}

function artifactUrlFor(project: Project, kind: string): string | null {
  return artifactFor(project, kind)?.url ?? null;
}

function proposalDeviceRows(proposal: Proposal): ProposalDeviceRow[] {
  const counts = new Map<string, number>();

  return proposal.devices.flatMap((device, index) => {
    const cell = proposalDeviceCell(device);
    if (!cell) return [];

    const type = String(device.device_type ?? device.type ?? "device");
    const typeLabel = labelFromToken(type);
    const nextCount = (counts.get(type) ?? 0) + 1;
    counts.set(type, nextCount);

    return [
      {
        key: device.id ?? `${type}-${index}`,
        label: device.label ?? `${typeLabel} ${nextCount}`,
        typeLabel,
        deviceType: type,
        cell,
      },
    ];
  });
}

function proposalDeviceCell(device: ProposalDevice): MatrixCell | null {
  if (!Array.isArray(device.cell) || device.cell.length < 2) return null;

  const row = Number(device.cell[0]);
  const col = Number(device.cell[1]);
  if (!Number.isFinite(row) || !Number.isFinite(col)) return null;

  return [row, col];
}

function labelFromToken(value: string): string {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function checkoutRedirectUrl(checkout: CheckoutSession): string {
  if (checkout.checkout_url.startsWith("manual://")) {
    return `/checkout/return?checkout_session_id=${encodeURIComponent(checkout.checkout_session_id)}`;
  }

  return checkout.checkout_url;
}

function assetUrl(path: string): string {
  if (/^(https?:|blob:|data:)/.test(path)) return path;

  const base = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api").replace(/\/$/, "");
  const origin = base.endsWith("/api") ? base.slice(0, -4) : base;
  return `${origin}${path.startsWith("/") ? path : `/${path}`}`;
}

function formatCell(cell: number[] | null): string {
  return cell && cell.length === 2 ? `row ${cell[0]}, col ${cell[1]}` : "not placed";
}

function reviewSaveStateLabel(state: ReviewSaveState): string {
  if (state === "saving") return "Saving checks...";
  if (state === "saved") return "Checks updated";
  if (state === "error") return "Save failed";
  return "Not saved yet";
}

function reviewDraftKey(markers: ReviewMarkers, patches: ReviewPatch[]): string {
  return JSON.stringify({
    mainEntry: markers.mainEntry,
    electricBoard: markers.electricBoard,
    patches,
  });
}

function reviewValidationText(item: ReviewValidationItem): string {
  if (item.ok) {
    const okMessages: Record<string, string> = {
      marker_main: "Front door marker is placed.",
      marker_board: "Electrical board marker is placed.",
      struct_patches: "Your plan edits are valid.",
      main_door_cell: "Front door is on a door cell.",
      board_interior: "Electrical board is inside the home.",
      main_entry_exterior: "Front door has an outdoor cell directly next to it.",
      no_interior: "The plan includes indoor space.",
      int_ext_adj: "Indoor and outdoor areas are separated.",
      exterior_island: "Outdoor areas connect correctly.",
      opening_adjacent_free: "Doors and windows touch indoor or outdoor space.",
      opening_geometry: "Door and window shapes look reasonable.",
    };
    return okMessages[item.id] ?? item.label;
  }

  const failMessages: Record<string, string> = {
    marker_main: "Place the front door marker on the main entrance door.",
    marker_board: "Place the electrical board marker inside the home.",
    struct_patches: "One plan edit is outside the plan or uses an invalid cell type.",
    main_door_cell: "Move the front door marker to a cell marked as Door.",
    board_interior: "Move the electrical board marker to an Interior cell.",
    main_entry_exterior: "Move the front door to a Door cell with Outdoor directly next to it.",
    no_interior: "Mark at least one room or indoor area as Interior.",
    int_ext_adj: "Some indoor cells touch outdoor cells directly. Add a wall, door, or window between them.",
    exterior_island: "An outdoor area appears trapped inside the home. Check if a patio or empty area was marked incorrectly.",
    opening_adjacent_free: "A door or window is isolated. It must touch an indoor or outdoor cell.",
    opening_geometry: "Check the highlighted doors or windows. The surrounding wall shape may need correction.",
  };

  return failMessages[item.id] ?? item.detail ?? "Check the highlighted cells and correct this part of the plan.";
}

function coordsPreview(cells: MatrixCell[], limit = 8): string {
  if (!cells.length) return "none";
  const rendered = cells
    .slice(0, limit)
    .map(([row, col]) => `(${row},${col})`)
    .join(", ");
  const extra = cells.length - Math.min(cells.length, limit);
  return extra > 0 ? `${rendered} (+${extra} more)` : rendered;
}

function validationCellsFromReview(review: Review | null): MatrixValidationCells {
  if (!review) return {};
  return {
    error: normalizeMatrixCells(review.validation.error_cells),
    warningShort: normalizeMatrixCells(review.validation.warning_short_cells),
    warningLong: normalizeMatrixCells(review.validation.warning_long_cells),
  };
}

function normalizeMatrixCells(rawCells: number[][] | undefined): MatrixCell[] {
  if (!Array.isArray(rawCells)) return [];
  return rawCells.flatMap((cell) => {
    if (!Array.isArray(cell) || cell.length < 2) return [];
    const row = Number(cell[0]);
    const col = Number(cell[1]);
    if (!Number.isInteger(row) || !Number.isInteger(col) || row < 0 || col < 0) return [];
    return [[row, col] as MatrixCell];
  });
}

function instructionForMode(mode: ReviewMode, paintTool: PaintTool): string {
  if (mode === "view") return "Review the detected layout";
  if (mode === "main_entry") return "Click the main door on the plan";
  if (mode === "electric_board") return "Click the electrical board location";
  if (paintTool === "line") return "Drag to adjust a straight line";
  if (paintTool === "area") return "Drag to adjust a zone";
  return "Click or drag to adjust the plan";
}

function normalizePatches(rawPatches: Array<Record<string, number>>): ReviewPatch[] {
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

function applyPatchesToStruct(struct: number[][] | null, patches: ReviewPatch[]): number[][] | null {
  if (!struct?.length) return null;
  const next = struct.map((row) => [...row]);
  for (const patch of patches) {
    if (next[patch.r]?.[patch.c] !== undefined) {
      next[patch.r][patch.c] = patch.v;
    }
  }
  return next;
}

function cellKey(row: number, col: number): string {
  return `${row}:${col}`;
}

function messageFrom(exc: unknown, fallback: string): string {
  return exc instanceof Error ? exc.message : fallback;
}
