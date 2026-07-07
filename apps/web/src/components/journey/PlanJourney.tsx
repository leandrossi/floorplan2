"use client";

import { FormEvent, type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, api, type EntryContext } from "@/lib/api";
import { previousStep, stepForProject, stepIndex, type JourneyStep } from "@/lib/flow";
import { formatCents } from "@/lib/money";
import { getSalesActor, type SalesActor } from "@/lib/salesAuth";
import type {
  ArtifactSummary,
  CanvasPreset,
  CheckoutSession,
  DrawnFloorplanGridResponse,
  KitPriceSnapshot,
  PlannerRun,
  PlannerRunSummary,
  Project,
  Proposal,
  ProposalDevice,
  Risk,
  Review,
  RoomCandidate,
  ReviewValidationItem,
  SalesCheckoutLink,
  UUID,
} from "@/lib/types";
import { AssistantWidget } from "@/components/assistant/AssistantWidget";
import { Alert, Button, Field, Loading, SelectInput, TextInput } from "@/components/ui";
import { WizardShell } from "./WizardShell";
import { FloorSetupStep } from "./FloorSetupStep";
import { FloorReviewSwitcher } from "./FloorSetupComponents";

const MAX_UPLOAD_BYTES = 20 * 1024 * 1024;
import {
  MatrixViewport,
  ROOM_PAINT_VALUE,
  deviceImageSrc,
  type MatrixCell,
  type MatrixDeviceMarker,
  type MatrixValidationCells,
} from "./MatrixViewport";
import { VisualGuidanceController } from "./visual-guidance";
import styles from "./Journey.module.css";

type PlanJourneyProps = {
  projectId: UUID;
  expectedEntryContext?: EntryContext;
};

type RefreshOptions = {
  step?: JourneyStep;
  activeFloorId?: string | null;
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

type ReviewMarkerPayload = {
  main_entry_json?: number[] | null;
  alarm_panel_location_json?: number[] | null;
  electric_board_json?: number[] | null;
  current_step?: string | null;
  struct_patch_json?: Array<Record<string, number>>;
};

type ReviewStage = "plan-validation" | "main-entry" | "alarm-panel-location";

function hasFloorScope(project: Project): boolean {
  return project.floors.length > 0;
}

function showsFloorSwitcher(project: Project): boolean {
  return project.floors.length > 1;
}

function isMultiFloorProject(project: Project): boolean {
  return project.floors.length > 1;
}

function mainFloorForProject(project: Project): Project["floors"][number] | null {
  return project.floors.find((floor) => floor.is_main_floor) ?? project.floors[0] ?? null;
}

function initialActiveFloorId(project: Project): string | null {
  return project.active_floor_id ?? project.floors[0]?.floor_id ?? null;
}

function resolveActiveFloorId(
  project: Project,
  currentFloorId: string | null,
  requestedFloorId?: string | null,
): string | null {
  const floorIds = new Set(project.floors.map((floor) => floor.floor_id));
  if (requestedFloorId && floorIds.has(requestedFloorId)) return requestedFloorId;
  if (currentFloorId && floorIds.has(currentFloorId)) return currentFloorId;
  return initialActiveFloorId(project);
}

function plannerRunForScope(
  project: Project,
  activeFloorId: string | null,
): PlannerRun | PlannerRunSummary | null {
  if (hasFloorScope(project) && activeFloorId) {
    return project.floors.find((floor) => floor.floor_id === activeFloorId)?.latest_planner_run ?? null;
  }
  return project.latest_planner_run;
}

function sourcePlanForScope(
  project: Project,
  activeFloor: Project["floors"][number] | null,
): { url: string | null; mime: string | null } {
  const upload = hasFloorScope(project) ? activeFloor?.active_upload : project.active_upload;
  if (upload) {
    const url = upload.preview_url ?? upload.source_url ?? null;
    const mime = upload.preview_url ? upload.mime_type ?? "image/png" : upload.mime_type ?? null;
    if (url) return { url, mime };
  }

  const sourcePlanArtifact = artifactFor(project, "upload_preview") ?? artifactFor(project, "upload");
  return {
    url: sourcePlanArtifact?.url ?? project.active_upload?.preview_url ?? project.active_upload?.source_url ?? null,
    mime:
      sourcePlanArtifact?.mime_type ??
      (project.active_upload?.preview_url ? project.active_upload.mime_type ?? "image/png" : project.active_upload?.mime_type ?? null),
  };
}
type ReviewSaveState = "idle" | "saving" | "saved" | "error";
type UploadEntryMode = "file" | "draw";
type DrawSubStep = 0 | 1 | 2;
const PLANNER_RUN_POLL_INTERVAL_MS = 1500;

const CANVAS_PRESET_OPTIONS: Array<{ id: CanvasPreset; label: string; hint: string }> = [
  { id: "small", label: "Small home", hint: "60 x 60 cells" },
  { id: "medium", label: "Medium home", hint: "80 x 80 cells" },
  { id: "large", label: "Large home", hint: "100 x 100 cells" },
];

type RoomNameDraft = {
  room_key: string;
  name: string;
};

type ProjectRoomNameValidation = {
  canContinue: boolean;
  currentFloorCanContinue: boolean;
  errorsByFloor: Record<string, Record<string, string[]>>;
  blockingErrors: string[];
  nextIncompleteFloorId: string | null;
  namedRequiredCount: number;
  requiredCount: number;
};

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
  { value: ROOM_PAINT_VALUE, label: "Room", kind: "room" },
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
  "room-naming": {
    title: "Name the rooms",
    subtitle: "Add clear room names so the protection plan can be easier to review.",
    watermark: "PLAN / 04",
  },
  "main-entry": {
    title: "Mark the main door",
    subtitle: "Show us the entrance you normally use so the keypad and access protection make sense.",
    watermark: "PLAN / 05",
  },
  "alarm-panel-location": {
    title: "Donde ponemos el panel de alarmas",
    subtitle: "Mark the most logical interior point for the alarm panel installation.",
    watermark: "PLAN / 06",
  },
  "electric-board": {
    title: "Donde ponemos el panel de alarmas",
    subtitle: "Mark the most logical interior point for the alarm panel installation.",
    watermark: "PLAN / 06",
  },
  risk: {
    title: "Review the diagnosis",
    subtitle: "See the zones that should be protected first.",
    watermark: "PLAN / 07",
  },
  proposals: {
    title: "Review the recommended kit",
    subtitle: "Inspect the proposed devices and where they sit on the approved plan.",
    watermark: "PLAN / 08",
  },
  price: {
    title: "Confirm the price",
    subtitle: "Review the selected kit, line items, and demo checkout readiness.",
    watermark: "PLAN / 09",
  },
  checkout: {
    title: "Checkout details",
    subtitle: "Add contact and service-address details for the demo checkout.",
    watermark: "PLAN / 10",
  },
  confirmation: {
    title: "Proposal generated",
    subtitle: "The demo proposal is ready for the next commercial step.",
    watermark: "PLAN / 11",
  },
};

export function PlanJourney({ projectId, expectedEntryContext = "self_serve" }: PlanJourneyProps) {
  const router = useRouter();
  const [project, setProject] = useState<Project | null>(null);
  const [currentStep, setCurrentStep] = useState<JourneyStep>("qualification");
  const [snapshot, setSnapshot] = useState<KitPriceSnapshot | null>(null);
  const [activeFloorId, setActiveFloorId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [salesActor, setSalesActor] = useState<SalesActor | null>(null);
  const [loading, setLoading] = useState(true);
  const routeAccess = useMemo(
    () => ({ actor: salesActor, entryContext: expectedEntryContext }),
    [expectedEntryContext, salesActor],
  );
  const trackVisualGuidanceApiEvent = useCallback(
    (eventName: string, properties: Record<string, unknown>) => api.trackEvent(eventName, properties),
    [],
  );

  async function refresh(options: RefreshOptions = {}) {
    const nextProject = await api.getProject(projectId, routeAccess);
    if (nextProject.entry_context !== expectedEntryContext) {
      router.replace(canonicalPlanPath(nextProject));
      return;
    }
    setProject(nextProject);
    setActiveFloorId((current) => resolveActiveFloorId(nextProject, current, options.activeFloorId));
    setCurrentStep(options.step ?? stepForProject(nextProject));
  }

  useEffect(() => {
    const actor = expectedEntryContext === "assisted_sales" ? getSalesActor() : null;
    setSalesActor(actor);
    if (expectedEntryContext === "assisted_sales" && !actor) {
      setLoading(false);
      return;
    }

    async function loadProject() {
      try {
        const nextProject = await api.getProject(projectId, {
          actor,
          entryContext: expectedEntryContext,
        });
        if (nextProject.entry_context !== expectedEntryContext) {
          router.replace(canonicalPlanPath(nextProject));
          return;
        }
        setProject(nextProject);
        setActiveFloorId((current) => resolveActiveFloorId(nextProject, current));
        setCurrentStep(stepForProject(nextProject));
      } catch (exc) {
        if (exc instanceof ApiError && exc.status === 403 && expectedEntryContext === "self_serve") {
          router.replace(`/vendedor-alarmas/plan/${projectId}`);
          return;
        }
        setError(exc instanceof Error ? exc.message : "Could not load this plan.");
      } finally {
        setLoading(false);
      }
    }

    void loadProject();
  }, [expectedEntryContext, projectId, router]);

  if (loading) {
    return (
      <main className={styles.wizardLoading}>
        <Loading label="Loading plan" />
      </main>
    );
  }

  if (expectedEntryContext === "assisted_sales" && !salesActor) {
    return <SalesAccessRequired />;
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
        <VisualGuidanceController
          entryContext={project.entry_context as EntryContext}
          projectId={project.project_id}
          step={currentStep}
          trackEvent={trackVisualGuidanceApiEvent}
        />
        <StepRouter
          actor={salesActor}
          project={project}
          step={currentStep}
          snapshot={snapshot}
          activeFloorId={activeFloorId}
          onActiveFloorChange={setActiveFloorId}
          onSnapshot={setSnapshot}
          onStep={setCurrentStep}
          onError={setError}
          onRefresh={refresh}
        />
      </div>
      <AssistantWidget
        entryContext={expectedEntryContext}
        projectId={project.project_id}
        stepId={currentStep}
      />
    </WizardShell>
  );
}

function StepRouter({
  actor,
  project,
  step,
  snapshot,
  activeFloorId,
  onActiveFloorChange,
  onSnapshot,
  onStep,
  onError,
  onRefresh,
}: {
  actor: SalesActor | null;
  project: Project;
  step: JourneyStep;
  snapshot: KitPriceSnapshot | null;
  activeFloorId: string | null;
  onActiveFloorChange: (floorId: string | null) => void;
  onSnapshot: (snapshot: KitPriceSnapshot | null) => void;
  onStep: (step: JourneyStep) => void;
  onError: (message: string | null) => void;
  onRefresh: (options?: RefreshOptions) => Promise<void>;
}) {
  const common = { actor, project, onError, onRefresh };
  const previous = previousStep(step);
  let content: ReactNode;

  if (step === "qualification") {
    content = <QualificationStep {...common} />;
  } else if (step === "upload") {
    content = <UploadStep {...common} />;
  } else if (step === "plan-validation") {
    content = <ReviewStep {...common} activeFloorId={activeFloorId} onActiveFloorChange={onActiveFloorChange} stage="plan-validation" onStep={onStep} />;
  } else if (step === "room-naming") {
    content = <RoomNamingStep {...common} activeFloorId={activeFloorId} onActiveFloorChange={onActiveFloorChange} onContinue={() => onStep("main-entry")} />;
  } else if (step === "main-entry") {
    content = <ReviewStep {...common} activeFloorId={activeFloorId} onActiveFloorChange={onActiveFloorChange} stage="main-entry" onStep={onStep} />;
  } else if (step === "alarm-panel-location" || step === "electric-board") {
    content = <ReviewStep {...common} activeFloorId={activeFloorId} onActiveFloorChange={onActiveFloorChange} stage="alarm-panel-location" onStep={onStep} />;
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

function QualificationStep({ actor, project, onError, onRefresh }: StepProps) {
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onError(null);
    const form = new FormData(event.currentTarget);
    try {
      await api.updateQualification(
        project.project_id,
        {
          property_type: form.get("property_type"),
          occupancy_type: form.get("occupancy_type"),
          objective: form.get("objective"),
          city_area: form.get("city_area"),
        },
        projectAccess(project, actor),
      );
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

function UploadStep({ actor, project, onError, onRefresh }: StepProps) {
  return <FloorSetupStep actor={actor} project={project} onError={onError} onRefresh={onRefresh} />;
}

function RoomNamingStep({
  actor,
  project,
  onError,
  activeFloorId,
  onActiveFloorChange,
  onContinue,
}: StepProps & { activeFloorId: string | null; onActiveFloorChange: (floorId: string | null) => void; onContinue: () => void }) {
  const [review, setReview] = useState<Review | null>(null);
  const [floorReviews, setFloorReviews] = useState<Record<string, Review>>({});
  const [bundle, setBundle] = useState<ReviewBundle | null>(null);
  const [drafts, setDrafts] = useState<RoomNameDraft[]>([]);
  const [selectedRoomKey, setSelectedRoomKey] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [saveState, setSaveState] = useState<ReviewSaveState>("idle");
  const autosaveSeqRef = useRef(0);
  const lastSavedDraftRef = useRef<string | null>(null);

  const activeReviewLoaded =
    !hasFloorScope(project) || !activeFloorId || (review?.floor_id ?? null) === activeFloorId;
  const roomNamesLoading = loading || !activeReviewLoaded;
  const activeRoomNameReview = activeReviewLoaded ? review : null;
  const activeRoomNameDrafts = activeReviewLoaded ? drafts : [];
  const candidates = activeRoomNameReview?.room_candidates ?? [];
  const activeRoomNameFloorKey = roomNameFloorKey(project, activeFloorId);
  const selectedCandidate =
    candidates.find((candidate) => candidate.room_key === selectedRoomKey) ?? candidates[0] ?? null;
  const projectRoomNameValidation = useMemo(
    () => validateProjectRoomNameDrafts(project, floorReviews, activeFloorId, activeRoomNameReview, activeRoomNameDrafts),
    [activeFloorId, activeRoomNameDrafts, activeRoomNameReview, floorReviews, project],
  );
  const serverFieldErrors = useMemo(
    () =>
      activeReviewLoaded && roomNamesDraftKey(drafts) === lastSavedDraftRef.current
        ? roomNameFieldErrorsFromReview(review)
        : {},
    [activeReviewLoaded, drafts, review],
  );
  const projectFieldErrors = projectRoomNameValidation.errorsByFloor[activeRoomNameFloorKey] ?? {};
  const fieldErrors = useMemo(
    () => mergeRoomNameErrors(projectFieldErrors, serverFieldErrors),
    [projectFieldErrors, serverFieldErrors],
  );
  const effectiveStruct = useMemo(
    () => applyPatchesToStruct(bundle?.struct ?? null, normalizePatches(activeRoomNameReview?.struct_patch_json ?? [])),
    [activeRoomNameReview, bundle],
  );

  useEffect(() => {
    let cancelled = false;

    async function loadReview() {
      setLoading(true);
      setReview(null);
      setFloorReviews({});
      setBundle(null);
      setDrafts([]);
      setSelectedRoomKey(null);
      setSaveState("idle");
      lastSavedDraftRef.current = null;
      autosaveSeqRef.current += 1;
      onError(null);
      try {
        const access = projectAccess(project, actor);
        const nextReviews = hasFloorScope(project)
          ? await Promise.all(
              project.floors.map((floor) => api.getFloorReview(project.project_id, floor.floor_id, access)),
            )
          : [await api.getReview(project.project_id, access)];
        const nextReview = hasFloorScope(project)
          ? nextReviews.find((floorReview) => floorReview.floor_id === activeFloorId) ?? nextReviews[0]
          : nextReviews[0];
        if (cancelled || !nextReview) return;
        setFloorReviews(roomReviewCacheFromList(project, nextReviews));
        applyRoomNameSnapshot(nextReview);

        const bundleUrl = nextReview.artifacts.review_bundle_url;
        if (!bundleUrl) return;
        const response = await fetch(assetUrl(bundleUrl));
        if (!response.ok) throw new Error("Could not load review matrix.");
        const nextBundle = (await response.json()) as ReviewBundle;
        if (!cancelled) setBundle(nextBundle);
      } catch (exc) {
        if (!cancelled) onError(messageFrom(exc, "Room names are not ready yet."));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void loadReview();
    return () => {
      cancelled = true;
    };
  }, [actor, activeFloorId, project, onError]);

  useEffect(() => {
    if (!review || loading || !activeReviewLoaded) return;

    const draftKey = roomNamesDraftKey(drafts);
    if (draftKey === lastSavedDraftRef.current) return;

    const requestSeq = autosaveSeqRef.current + 1;
    autosaveSeqRef.current = requestSeq;
    setSaveState("saving");

    const handle = window.setTimeout(() => {
      const access = projectAccess(project, actor);
      const payload = {
        room_names_json: roomNamesPayload(candidates, drafts),
        current_step: "room-naming",
      };
      const savePromise =
        hasFloorScope(project) && activeFloorId
          ? api.saveFloorReviewMarkers(project.project_id, activeFloorId, payload, access)
          : api.saveReviewMarkers(project.project_id, payload, access);
      savePromise
        .then((saved) => {
          if (autosaveSeqRef.current !== requestSeq) return;
          applyRoomNameSnapshot(saved);
          setFloorReviews((current) => cacheRoomReview(project, current, saved, activeFloorId));
          setSaveState("saved");
          onError(null);
        })
        .catch((exc) => {
          if (autosaveSeqRef.current !== requestSeq) return;
          setSaveState("error");
          onError(messageFrom(exc, "Could not save room names."));
        });
    }, 550);

    return () => window.clearTimeout(handle);
  }, [activeReviewLoaded, actor, activeFloorId, candidates, drafts, loading, onError, project, review]);

  function applyRoomNameSnapshot(nextReview: Review) {
    const nextDrafts = roomDraftsFromReview(nextReview);
    lastSavedDraftRef.current = roomNamesDraftKey(nextDrafts);
    setReview(nextReview);
    setDrafts(nextDrafts);
    setSelectedRoomKey((current) => current ?? nextDrafts[0]?.room_key ?? null);
  }

  function updateDraft(roomKey: string, name: string) {
    setDrafts((current) =>
      current.map((draft) => (draft.room_key === roomKey ? { ...draft, name } : draft)),
    );
  }

  async function saveRoomNamesNow(nextCurrentStep: JourneyStep = "room-naming"): Promise<Review | null> {
    if (!review) {
      onError("Room names are not ready yet.");
      return null;
    }

    const requestSeq = autosaveSeqRef.current + 1;
    autosaveSeqRef.current = requestSeq;
    setBusy(true);
    setSaveState("saving");
    onError(null);

    try {
      const access = projectAccess(project, actor);
      const payload = {
        room_names_json: roomNamesPayload(candidates, drafts),
        current_step: nextCurrentStep,
      };
      const saved =
        hasFloorScope(project) && activeFloorId
          ? await api.saveFloorReviewMarkers(project.project_id, activeFloorId, payload, access)
          : await api.saveReviewMarkers(project.project_id, payload, access);
      if (autosaveSeqRef.current === requestSeq) {
        applyRoomNameSnapshot(saved);
        setFloorReviews((current) => cacheRoomReview(project, current, saved, activeFloorId));
        setSaveState("saved");
      }
      return saved;
    } catch (exc) {
      setSaveState("error");
      onError(messageFrom(exc, "Could not save room names."));
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function continueToMainEntry() {
    if (!projectRoomNameValidation.currentFloorCanContinue) return;

    const shouldContinue = projectRoomNameValidation.canContinue;
    const saved = await saveRoomNamesNow(shouldContinue ? "main-entry" : "room-naming");
    if (!saved) return;

    const access = projectAccess(project, actor);
    const reviews = await reviewsForAllFloors(project, access, "room-naming", saved);
    const nextCache = roomReviewCacheFromPairs(project, reviews);
    setFloorReviews(nextCache);
    const validationAfterSave = validateProjectRoomNameDrafts(
      project,
      nextCache,
      saved.floor_id ?? activeFloorId,
      saved,
      roomDraftsFromReview(saved),
    );
    if (validationAfterSave.nextIncompleteFloorId) {
      onActiveFloorChange(validationAfterSave.nextIncompleteFloorId);
      onError(`${floorLabel(project, validationAfterSave.nextIncompleteFloorId)} still needs required room names before continuing.`);
      return;
    }
    if (!validationAfterSave.canContinue) {
      onError(validationAfterSave.blockingErrors[0] ?? "Room names must be complete and unique across all floors.");
      return;
    }

    void api.trackEvent("web_room_names_saved", { project_id: project.project_id });
    onContinue();
  }

  const requiredCount = projectRoomNameValidation.requiredCount;
  const namedRequiredCount = projectRoomNameValidation.namedRequiredCount;
  const roomNameBlockers = Array.from(
    new Set([...(activeRoomNameReview ? roomNameBlockingErrors(activeRoomNameReview) : []), ...projectRoomNameValidation.blockingErrors]),
  );
  const roomNameCtaTarget = projectRoomNameValidation.nextIncompleteFloorId;
  const roomNameCtaEnabled =
    projectRoomNameValidation.currentFloorCanContinue &&
    (projectRoomNameValidation.canContinue || Boolean(roomNameCtaTarget));
  const roomNameCtaLabel = busy
    ? "Saving..."
    : roomNameCtaTarget && !projectRoomNameValidation.canContinue
      ? `Save and go to ${floorLabel(project, roomNameCtaTarget)}`
      : project.entry_context === "assisted_sales"
        ? "Confirm completed names"
        : "Continue to main door";
  const highlightedRoom = selectedCandidate
    ? { source: selectedCandidate.source, rawId: selectedCandidate.raw_id }
    : null;

  return (
    <div className={styles.reviewLayout}>
      <div className={styles.reviewHeader}>
        <div>
          <span className={styles.stepBadge}>Room names</span>
          <h2>Name each required room.</h2>
          <p className={styles.muted}>
            Keep labels short and unique so the proposal can refer to each protected room clearly.
          </p>
        </div>
        <div className={projectRoomNameValidation.canContinue ? styles.reviewStatusGood : styles.reviewStatusNeedsWork}>
          <strong>{projectRoomNameValidation.canContinue ? "Names ready" : "Names needed"}</strong>
          <span>
            {requiredCount
              ? `${namedRequiredCount} of ${requiredCount} required rooms named${showsFloorSwitcher(project) ? " across all floors" : ""}`
              : roomNamesLoading
                ? "Loading areas"
                : "No required areas detected"}
          </span>
        </div>
      </div>

      {showsFloorSwitcher(project) ? (
        <FloorReviewSwitcher
          floors={project.floors}
          activeFloorId={activeFloorId}
          onChange={onActiveFloorChange}
        />
      ) : null}

      <div className={styles.roomNamingWorkspace}>
        <section className={styles.reviewVisualCard}>
          <div className={styles.reviewVisualHeader}>
            <span>Areas</span>
            <small>
              {selectedCandidate
                ? `${roomCandidateLabel(selectedCandidate, candidates)} selected`
                : "Focus a room name to highlight it"}
            </small>
          </div>
          <MatrixViewport
            struct={effectiveStruct}
            rooms={bundle?.rooms ?? null}
            roomsInferred={bundle?.rooms_inferred ?? null}
            highlightedRoom={highlightedRoom}
            showRoomLayers={false}
            ariaLabel="Room naming floorplan"
            emptyLabel={roomNamesLoading ? "Loading areas..." : "Area matrix unavailable."}
          />
        </section>

        <aside className={styles.reviewTools}>
          <div>
            <h3>Required room names</h3>
            <p className={styles.muted}>
              Use real room names. Examples stay as placeholders and are never saved automatically.
            </p>
          </div>

          {roomNamesLoading ? (
            <Loading label="Loading room names" />
          ) : candidates.length ? (
            <div className={styles.roomNameList}>
              {candidates.map((candidate, index) => {
                const draft = drafts.find((item) => item.room_key === candidate.room_key);
                const errors = fieldErrors[candidate.room_key] ?? [];
                const errorId = `${candidate.room_key}-name-error`;
                const label = roomCandidateLabel(candidate, candidates);

                return (
                  <div
                    className={styles.roomNameRow}
                    data-selected={candidate.room_key === selectedCandidate?.room_key}
                    key={candidate.room_key}
                  >
                    <label className={styles.roomNameField}>
                      <span>
                        {label}
                        <small>{candidate.required ? "Required" : "Optional"}</small>
                      </span>
                      <TextInput
                        aria-describedby={errors.length ? errorId : undefined}
                        aria-invalid={errors.length ? true : undefined}
                        aria-label={`${label} room name`}
                        autoComplete="off"
                        placeholder={roomNamePlaceholder(index)}
                        value={draft?.name ?? ""}
                        onChange={(event) => updateDraft(candidate.room_key, event.currentTarget.value)}
                        onFocus={() => setSelectedRoomKey(candidate.room_key)}
                      />
                    </label>
                    {errors.length ? (
                      <p className={styles.fieldError} id={errorId}>
                        {errors.join(" ")}
                      </p>
                    ) : null}
                  </div>
                );
              })}
            </div>
          ) : (
            <Alert tone="success">No required rooms were detected for this plan.</Alert>
          )}

          <RoomNameProblemList review={review} blockingErrors={roomNameBlockers} />

          <div className={styles.correctionSummary}>
            <strong>{namedRequiredCount}</strong>
            <span>{requiredCount === 1 ? "required room named" : "required rooms named"}</span>
            <small className={styles.reviewSaveState} data-state={saveState}>
              {roomNameSaveStateLabel(saveState)}
            </small>
          </div>

          <div className={styles.actions}>
            <Button
              type="button"
              onClick={() => void continueToMainEntry()}
              disabled={busy || loading || !review || !roomNameCtaEnabled}
            >
              {roomNameCtaLabel}
            </Button>
          </div>
        </aside>
      </div>
    </div>
  );
}

function ReviewStep({
  actor,
  project,
  activeFloorId,
  onActiveFloorChange,
  stage,
  onStep,
  onError,
  onRefresh,
}: StepProps & { activeFloorId: string | null; onActiveFloorChange: (floorId: string | null) => void; stage: ReviewStage; onStep: (step: JourneyStep) => void }) {
  const isMultiFloor = isMultiFloorProject(project);
  const mainFloor = mainFloorForProject(project);
  const reviewFloorId = stage === "main-entry" && isMultiFloor ? mainFloor?.floor_id ?? activeFloorId : activeFloorId;
  const activeFloor = project.floors.find((floor) => floor.floor_id === reviewFloorId) ?? null;
  const [review, setReview] = useState<Review | null>(null);
  const [bundle, setBundle] = useState<ReviewBundle | null>(null);
  const [mode, setMode] = useState<ReviewMode>("view");
  const [paintTool, setPaintTool] = useState<PaintTool>("cell");
  const [paintValue, setPaintValue] = useState(1);
  const [patches, setPatches] = useState<ReviewPatch[]>([]);
  const [drawnStruct, setDrawnStruct] = useState<number[][] | null>(null);
  const [drawSubStep, setDrawSubStep] = useState<DrawSubStep>(0);
  const [scaleInfo, setScaleInfo] = useState<DrawnFloorplanGridResponse | null>(null);
  const [markers, setMarkers] = useState<ReviewMarkers>({ mainEntry: null, electricBoard: null });
  const [showEditor, setShowEditor] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saveState, setSaveState] = useState<ReviewSaveState>("idle");
  const [plannerRun, setPlannerRun] = useState<PlannerRun | PlannerRunSummary | null>(() =>
    plannerRunForScope(project, reviewFloorId),
  );
  const lastSavedDraftRef = useRef<string | null>(null);
  const autosaveSeqRef = useRef(0);
  const isDrawn = isDrawnProject(project, review, reviewFloorId);
  const isDrawnEditOnlyInValidation =
    stage === "plan-validation" && project.global_source_type === "drawn";
  const useDrawWizardInValidation =
    isDrawn && stage === "plan-validation" && !isDrawnEditOnlyInValidation;
  const sourcePlan = sourcePlanForScope(project, activeFloor);
  const sourcePlanUrl = sourcePlan.url;
  const sourcePlanMime = sourcePlan.mime;
  const effectiveStruct = useMemo(() => {
    if (isDrawn) return drawnStruct ?? bundle?.struct ?? null;
    return applyPatchesToStruct(bundle?.struct ?? null, patches);
  }, [bundle, drawnStruct, isDrawn, patches]);
  const validationCells = useMemo(() => validationCellsFromReview(review), [review]);
  const visibleBlockingErrors = visibleReviewBlockingErrors(review, stage);
  const hasBlockingErrors = visibleBlockingErrors.length > 0;
  const readyToContinue =
    stage === "plan-validation"
      ? Boolean(review && !hasBlockingErrors)
      : Boolean(review?.validation.approval_allowed);
  const matrixMode: ReviewMode =
    stage === "plan-validation"
      ? (isDrawnEditOnlyInValidation ? (showEditor ? mode : "view") : isDrawn || showEditor ? mode : "view")
      : mode;
  const missingFloorPlannerRun =
    stage === "plan-validation" && hasFloorScope(project) && activeFloor !== null && plannerRun === null;
  const waitingForPlanner =
    stage === "plan-validation" && plannerRun !== null && plannerRunIsActive(plannerRun);
  const plannerRunFailed =
    stage === "plan-validation" && plannerRun !== null && plannerRunIsFailed(plannerRun);
  const canLoadReview =
    !missingFloorPlannerRun &&
    (stage !== "plan-validation" || plannerRun === null || plannerRunIsSucceeded(plannerRun));

  useEffect(() => {
    if (stage === "main-entry") {
      setMode("main_entry");
      return;
    }
    if (stage === "alarm-panel-location") {
      setMode("electric_board");
      return;
    }
    if (isDrawnEditOnlyInValidation) {
      setMode(showEditor ? "paint" : "view");
      return;
    }
    setMode(isDrawn || showEditor ? "paint" : "view");
  }, [isDrawn, isDrawnEditOnlyInValidation, stage, showEditor]);

  useEffect(() => {
    if (!useDrawWizardInValidation) return;
    if (drawSubStep === 0) {
      setPaintTool("area");
      setPaintValue(ROOM_PAINT_VALUE);
      return;
    }
    if (drawSubStep === 1) {
      setPaintTool("line");
      setPaintValue(1);
      return;
    }
    setPaintTool("cell");
    setPaintValue(3);
  }, [drawSubStep, useDrawWizardInValidation]);

  useEffect(() => {
    if (stage === "main-entry" && isMultiFloor && mainFloor?.floor_id && activeFloorId !== mainFloor.floor_id) {
      onActiveFloorChange(mainFloor.floor_id);
    }
  }, [activeFloorId, isMultiFloor, mainFloor?.floor_id, onActiveFloorChange, stage]);

  useEffect(() => {
    setPlannerRun(plannerRunForScope(project, reviewFloorId));
  }, [project, reviewFloorId]);

  useEffect(() => {
    autosaveSeqRef.current += 1;
    setReview(null);
    setBundle(null);
    setPatches([]);
    setDrawnStruct(null);
    setDrawSubStep(0);
    setScaleInfo(null);
    setMarkers({ mainEntry: null, electricBoard: null });
    setShowEditor(false);
    setSaveState("idle");
    lastSavedDraftRef.current = null;
  }, [reviewFloorId]);

  function handleActiveFloorChange(nextFloorId: string) {
    onActiveFloorChange(nextFloorId);
  }

  useEffect(() => {
    if (stage !== "plan-validation" || !plannerRun || !plannerRunIsActive(plannerRun)) return;

    const plannerRunId = plannerRun.planner_run_id;
    let cancelled = false;
    let pollHandle: number | null = null;

    async function pollPlannerRun() {
      try {
        const nextRun = await api.getPlannerRun(plannerRunId, projectAccess(project, actor));
        if (cancelled) return;
        setPlannerRun(nextRun);
        if (plannerRunIsSucceeded(nextRun)) {
          onError(null);
          await onRefresh({ step: "plan-validation" });
          return;
        }
        if (plannerRunIsFailed(nextRun)) {
          onError(nextRun.error_message ?? "Floorplan analysis failed.");
          return;
        }
        pollHandle = window.setTimeout(pollPlannerRun, PLANNER_RUN_POLL_INTERVAL_MS);
      } catch (exc) {
        if (cancelled) return;
        onError(messageFrom(exc, "Could not check floorplan analysis status."));
        pollHandle = window.setTimeout(pollPlannerRun, PLANNER_RUN_POLL_INTERVAL_MS);
      }
    }

    void pollPlannerRun();
    return () => {
      cancelled = true;
      if (pollHandle !== null) window.clearTimeout(pollHandle);
    };
  }, [actor, plannerRun?.planner_run_id, plannerRun?.status, project.project_id, stage, onError, onRefresh]);

  useEffect(() => {
    if (!canLoadReview) return;

    let cancelled = false;

    async function loadReview() {
      try {
        const access = projectAccess(project, actor);
        const nextReview =
          hasFloorScope(project) && reviewFloorId
            ? await api.getFloorReview(project.project_id, reviewFloorId, access, stage)
            : await api.getReview(project.project_id, access, stage);
        if (cancelled) return;
        applyReviewSnapshot(nextReview);

        const bundleUrl = nextReview.artifacts.review_bundle_url;
        if (!bundleUrl) return;
        const response = await fetch(assetUrl(bundleUrl));
        if (!response.ok) throw new Error("Could not load review matrix.");
        const nextBundle = (await response.json()) as ReviewBundle;
        if (!cancelled) {
          setBundle(nextBundle);
          if (isDrawnProject(project, nextReview, reviewFloorId)) {
            setDrawnStruct(nextBundle.struct.map((row) => [...row]));
            setPatches([]);
            lastSavedDraftRef.current = drawnStructKey(nextBundle.struct);
          }
        }
      } catch (exc) {
        if (!cancelled) onError(messageFrom(exc, "Review is not ready yet."));
      }
    }

    void loadReview();
    return () => {
      cancelled = true;
    };
  }, [actor, canLoadReview, onError, project, reviewFloorId, stage]);

  useEffect(() => {
    if (!review || !bundle) return;

    const requestSeq = autosaveSeqRef.current + 1;
    autosaveSeqRef.current = requestSeq;
    setSaveState("saving");

    const handle = window.setTimeout(() => {
      if (isDrawn) {
        if (!drawnStruct?.length) return;
        const draftKey = drawnStructKey(drawnStruct);
        if (draftKey === lastSavedDraftRef.current) {
          setSaveState("saved");
          return;
        }
        const access = projectAccess(project, actor);
        const savePromise =
          hasFloorScope(project) && reviewFloorId
            ? api.saveDrawnFloorplanGridForFloor(project.project_id, reviewFloorId, drawnStruct, access)
            : api.saveDrawnFloorplanGrid(project.project_id, drawnStruct, access);
        savePromise
          .then(async (saved) => {
            if (autosaveSeqRef.current !== requestSeq) return;
            setScaleInfo(saved);
            const nextReview =
              hasFloorScope(project) && reviewFloorId
                ? await api.getFloorReview(project.project_id, reviewFloorId, access, stage)
                : await api.getReview(project.project_id, access, stage);
            applyReviewSnapshot(nextReview);
            const bundleUrl = nextReview.artifacts.review_bundle_url;
            if (bundleUrl) {
              const response = await fetch(assetUrl(bundleUrl));
              if (response.ok) {
                const nextBundle = (await response.json()) as ReviewBundle;
                setBundle(nextBundle);
                setDrawnStruct(nextBundle.struct.map((row) => [...row]));
                lastSavedDraftRef.current = drawnStructKey(nextBundle.struct);
              }
            } else {
              lastSavedDraftRef.current = draftKey;
            }
            setSaveState("saved");
            onError(null);
          })
          .catch((exc) => {
            if (autosaveSeqRef.current !== requestSeq) return;
            setSaveState("error");
            onError(messageFrom(exc, "Could not save the drawn floorplan."));
          });
        return;
      }

      const draftKey = reviewDraftKey(markers, patches);
      if (draftKey === lastSavedDraftRef.current) {
        setSaveState("saved");
        return;
      }
      const access = projectAccess(project, actor);
      const payload = reviewMarkerPayload(stage, markers, patches, currentStepForReviewStage(stage));
      const savePromise =
        hasFloorScope(project) && reviewFloorId
          ? api.saveFloorReviewMarkers(project.project_id, reviewFloorId, payload, access)
          : api.saveReviewMarkers(project.project_id, payload, access);
      savePromise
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
  }, [actor, bundle, drawnStruct, isDrawn, markers, onError, patches, project, review, reviewFloorId, stage]);

  function applyReviewSnapshot(nextReview: Review) {
    const nextPatches = normalizePatches(nextReview.struct_patch_json);
    const alarmPanelLocation = nextReview.alarm_panel_location_json ?? nextReview.electric_board_json;
    lastSavedDraftRef.current = reviewDraftKey(
      {
        mainEntry: nextReview.main_entry_json,
        electricBoard: alarmPanelLocation,
      },
      nextPatches,
    );
    setReview(nextReview);
    setMarkers({
      mainEntry: nextReview.main_entry_json,
      electricBoard: alarmPanelLocation,
    });
    setPatches(nextPatches);
  }

  async function saveDraft(nextCurrentStep: JourneyStep = currentStepForReviewStage(stage)): Promise<Review | null> {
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
      const access = projectAccess(project, actor);
      const payload = reviewMarkerPayload(stage, markers, patches, nextCurrentStep);
      const saved =
        hasFloorScope(project) && reviewFloorId
          ? await api.saveFloorReviewMarkers(project.project_id, reviewFloorId, payload, access)
          : await api.saveReviewMarkers(project.project_id, payload, access);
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
    const savedPanel = saved.alarm_panel_location_json ?? saved.electric_board_json;
    if (!savedPanel) {
      onError("Choose one floor and mark the alarm panel before generating the diagnosis.");
      return;
    }
    if (!saved.validation.approval_allowed) {
      onError("Review the marked points before generating the diagnosis.");
      return;
    }

    setBusy(true);
    onError(null);
    try {
      const access = projectAccess(project, actor);
      if (isMultiFloor) {
        const reviews = await reviewsForAllFloors(project, access, "alarm-panel-location", saved);
        const mainFloorId = mainFloor?.floor_id;
        const mainReview = reviews.find((item) => item.floorId === mainFloorId)?.review;
        if (!mainReview?.main_entry_json) {
          if (mainFloorId) onActiveFloorChange(mainFloorId);
          onError("Planta baja still needs the main door before diagnosis.");
          return;
        }
        const panelReviews = reviews.filter(({ review: floorReview }) => {
          return (floorReview.alarm_panel_location_json ?? floorReview.electric_board_json) !== null;
        });
        if (panelReviews.length !== 1) {
          onError("Select exactly one alarm panel location across all floors.");
          return;
        }

        for (const floor of project.floors) {
          await api.approveFloorReview(project.project_id, floor.floor_id, access);
          void api.trackEvent("web_review_approved", { project_id: project.project_id, floor_id: floor.floor_id });
        }
        await onRefresh({ step: "risk", activeFloorId: panelReviews[0]?.floorId ?? reviewFloorId });
      } else if (hasFloorScope(project) && reviewFloorId) {
        await api.approveFloorReview(project.project_id, reviewFloorId, access);
        void api.trackEvent("web_review_approved", { project_id: project.project_id, floor_id: reviewFloorId });
        await onRefresh({ step: "risk", activeFloorId: reviewFloorId });
      } else {
        await api.approveReview(project.project_id, access);
        void api.trackEvent("web_review_approved", { project_id: project.project_id, floor_id: reviewFloorId });
        await onRefresh();
      }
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
    const ops = value === ROOM_PAINT_VALUE ? roomCellOps(cells) : cells.map(([r, c]) => ({ r, c, v: value }));

    if (isDrawn) {
      setDrawnStruct((current) => {
        const baseStruct = current ?? bundle?.struct;
        if (!baseStruct?.length) return current;
        const next = baseStruct.map((row) => [...row]);
        for (const { r, c, v } of ops) {
          if (next[r]?.[c] !== undefined) next[r][c] = v;
        }
        return next;
      });
      return;
    }

    const baseStruct = bundle?.struct;
    if (!baseStruct?.length) return;

    setPatches((current) => {
      const byCell = new Map(current.map((patch) => [cellKey(patch.r, patch.c), patch]));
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
    });
  }

  function clearCorrections() {
    setPatches([]);
  }

  async function continueToRoomNaming() {
    const saved = await saveDraft("plan-validation");
    if (!saved) return;
    const access = projectAccess(project, actor);
    const reviews = await reviewsForAllFloors(project, access, "plan-validation", saved);
    const blocked = reviews.find(({ review: floorReview }) => visibleReviewBlockingErrors(floorReview, "plan-validation").length > 0);
    if (blocked) {
      onActiveFloorChange(blocked.floorId);
      onError(`${floorLabel(project, blocked.floorId)} still has plan corrections before room naming.`);
      return;
    }

    const advanced = await saveDraft("room-naming");
    if (!advanced) return;
    onStep("room-naming");
  }

  async function continueToAlarmPanel() {
    const saved = await saveDraft("alarm-panel-location");
    if (!saved) return;
    const access = projectAccess(project, actor);
    if (isMultiFloor) {
      const mainFloorId = mainFloor?.floor_id ?? reviewFloorId;
      const mainReview = saved.floor_id === mainFloorId
        ? saved
        : mainFloorId
          ? await api.getFloorReview(project.project_id, mainFloorId, access, "main-entry")
          : saved;
      if (!mainReview.main_entry_json) {
        if (mainFloorId) onActiveFloorChange(mainFloorId);
        onError("Planta baja still needs a main door before panel placement.");
        return;
      }
      if (mainFloorId) onActiveFloorChange(mainFloorId);
      onStep("alarm-panel-location");
      return;
    }

    const reviews = await reviewsForAllFloors(project, access, "main-entry", saved);
    const blocked = reviews.find(({ review: floorReview }) => !floorReview.main_entry_json);
    if (blocked) {
      onActiveFloorChange(blocked.floorId);
      onError(`${floorLabel(project, blocked.floorId)} still needs a main door before panel placement.`);
      return;
    }
    onStep("alarm-panel-location");
  }

  const interiorCellCount = countStructCells(effectiveStruct, 4);
  const drawStepReady =
    drawSubStep === 0
      ? interiorCellCount > 0
      : drawSubStep === 2
        ? hasExteriorAdjacentDoor(effectiveStruct)
        : true;

  const stageCopy =
    stage === "plan-validation" && useDrawWizardInValidation
      ? {
          badge: "Draw your home",
          heading: "Paint your floorplan on the grid",
          body:
            "Start with room areas, add internal walls if needed, then place doors and windows at real proportions.",
          status: scaleInfo
            ? `Estimated size ~ ${scaleInfo.estimated_width_m} m x ${scaleInfo.estimated_height_m} m`
            : interiorCellCount > 0
              ? "Drawing in progress"
              : "Canvas ready",
          matrixTitle: "Your floorplan",
          matrixHelp: drawSubStepCopy(drawSubStep, paintTool),
        }
      : stage === "plan-validation" && isDrawnEditOnlyInValidation
        ? {
            badge: "Plan check",
            heading: "Check your drawn floorplan",
            body:
              "Confirm walls, doors, windows, and zones look right. Adjust anything that does not match before continuing.",
            status: interiorCellCount > 0 ? `${interiorCellCount} interior cells drawn` : "Ready to review",
            matrixTitle: showEditor ? "Adjust drawn plan" : "Drawn plan",
            matrixHelp: showEditor
              ? instructionForMode(matrixMode, paintTool)
              : "Review the floorplan you drew during setup.",
          }
      : stage === "plan-validation"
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
            heading: isMultiFloor ? "Mark the main door on Planta baja." : "Mark the door you normally use to enter the home.",
            body: isMultiFloor
              ? "The front door belongs only on the ground floor; upper floors will skip this marker."
              : "We use it to place the keypad, outdoor siren, and main access protection correctly.",
            status: markers.mainEntry ? `Main door marked: ${formatCell(markers.mainEntry)}` : "Main door not marked yet",
            matrixTitle: "Main door",
            matrixHelp: isMultiFloor ? "Click the main entrance door on Planta baja." : "Click the main entrance door on the plan.",
          }
        : {
            badge: "Panel",
            heading: isMultiFloor ? "Choose one floor for the alarm panel." : "Mark where the alarm panel goes.",
            body: isMultiFloor
              ? "Use the floor tabs to choose a single floor, then mark the interior point for the alarm panel."
              : "Choose the most logical interior point to install the alarm panel.",
            status: markers.electricBoard
              ? `Alarm panel marked: ${formatCell(markers.electricBoard)}`
              : "Alarm panel not marked yet",
            matrixTitle: "Alarm panel",
            matrixHelp: isMultiFloor
              ? "Only one alarm panel is required across all floors."
              : "Click inside the area where the alarm panel should be installed.",
          };

  if (missingFloorPlannerRun) {
    return <PlannerRunMissingPanel floorLabel={activeFloor?.label ?? "This floor"} />;
  }

  if (waitingForPlanner || plannerRunFailed) {
    return (
      <PlannerRunStatusPanel
        failed={plannerRunFailed}
        plannerRun={plannerRun}
      />
    );
  }

  const mainEntryMissingDoor =
    stage === "main-entry" && Boolean(review) && Boolean(effectiveStruct) && countStructCells(effectiveStruct, 3) === 0;

  if (mainEntryMissingDoor) {
    return (
      <div className={styles.reviewLayout}>
        <div className={styles.reviewHeader}>
          <div>
            <span className={styles.stepBadge}>Plan check</span>
            <h2>Planta baja needs a door.</h2>
            <p className={styles.muted}>
              Main-door placement depends on a detected Door cell on the ground floor.
            </p>
          </div>
          <div className={styles.reviewStatusNeedsWork}>
            <strong>Door needed</strong>
            <span>Return to Plan Check and mark a door.</span>
          </div>
        </div>
        <section className={styles.reviewVisualCard}>
          <Alert tone="danger">Planta baja needs at least one door before continuing. Mark a door in Plan Check.</Alert>
          <div className={styles.actions}>
            <Button
              type="button"
              onClick={() => {
                if (mainFloor?.floor_id) onActiveFloorChange(mainFloor.floor_id);
                onStep("plan-validation");
              }}
            >
              Back to Plan Check
            </Button>
          </div>
        </section>
      </div>
    );
  }

  const displayedMainEntry = stage === "plan-validation" ? null : markers.mainEntry;
  const displayedElectricBoard = stage === "plan-validation" ? null : markers.electricBoard;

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

      {showsFloorSwitcher(project) && !(stage === "main-entry" && isMultiFloor) ? (
        <FloorReviewSwitcher
          floors={project.floors}
          activeFloorId={reviewFloorId}
          onChange={handleActiveFloorChange}
          globalSource={project.global_source_type}
        />
      ) : null}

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
              mainEntry={displayedMainEntry}
              electricBoard={displayedElectricBoard}
              showRoomLayers={stage === "plan-validation"}
              ariaLabel="Detected floorplan"
              emptyLabel="Loading the detected floorplan..."
              onPick={updateMarker}
              onPaint={paintCells}
            />
          </section>


          {!isDrawn && !isDrawnEditOnlyInValidation && stage === "plan-validation" ? (
            <section className={styles.reviewVisualCard}>
              <div className={styles.reviewVisualHeader}>
                <span>Original floorplan</span>
                <small>Uploaded file for this floor</small>
              </div>
              <FloorplanReference
                imageUrl={sourcePlanUrl}
                mimeType={sourcePlanMime}
                title="Uploaded floorplan reference"
                missingLabel="Original upload preview unavailable."
              />
            </section>
          ) : null}
        </div>

        <aside className={styles.reviewTools}>
          {stage === "plan-validation" ? (
            <>
              <div>
                <h3>
                  {useDrawWizardInValidation
                    ? "Draw your home step by step"
                    : isDrawnEditOnlyInValidation
                      ? "Does your drawn plan match this floor?"
                      : "Does the detected plan match your home?"}
                </h3>
                <p className={styles.muted}>
                  {useDrawWizardInValidation
                    ? drawSubStepDescription(drawSubStep)
                    : isDrawnEditOnlyInValidation
                      ? "Turn on adjustments if a wall, door, window, or area needs a correction before continuing."
                      : "If something does not match, turn on adjustments and mark what should be a wall, window, door, inside area, or outside area."}
                </p>
              </div>
              {useDrawWizardInValidation ? (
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
                  {!drawStepReady ? (
                    <small className={styles.muted}>{drawSubStepGateMessage(drawSubStep)}</small>
                  ) : null}
                </div>
              ) : null}
              <div className={styles.actions}>
                {useDrawWizardInValidation && drawSubStep < 2 ? (
                  <Button
                    type="button"
                    onClick={() => setDrawSubStep((current) => (current + 1) as DrawSubStep)}
                    disabled={!drawStepReady}
                  >
                    Next step
                  </Button>
                ) : (
                  <Button
                    type="button"
                    onClick={() => void continueToRoomNaming()}
                    disabled={busy || !review || hasBlockingErrors || (useDrawWizardInValidation && !drawStepReady)}
                  >
                    {busy ? "Saving..." : "Confirm plan and continue"}
                  </Button>
                )}
                {(!useDrawWizardInValidation && (!isDrawn || isDrawnEditOnlyInValidation)) ? (
                  <Button
                    type="button"
                    variant="quiet"
                    onClick={() => setShowEditor((current) => !current)}
                  >
                    {showEditor
                      ? "Hide adjustments"
                      : isDrawnEditOnlyInValidation
                        ? "Adjust drawn plan"
                        : "Adjust detected plan"}
                  </Button>
                ) : null}
              </div>
              {useDrawWizardInValidation || showEditor ? (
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
                            if (cellType.value === ROOM_PAINT_VALUE) setPaintTool("area");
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
                {isDrawn ? (
                  <>
                    <strong>{interiorCellCount}</strong>
                    <span>{interiorCellCount === 1 ? "interior cell painted" : "interior cells painted"}</span>
                  </>
                ) : (
                  <>
                    <strong>{patches.length}</strong>
                    <span>{patches.length === 1 ? "adjustment made" : "adjustments made"}</span>
                    <button type="button" onClick={clearCorrections} disabled={!patches.length}>
                      Clear adjustments
                    </button>
                  </>
                )}
                <small className={styles.reviewSaveState} data-state={saveState}>
                  {reviewSaveStateLabel(saveState)}
                </small>
              </div>
              <ReviewProblemList review={review} hideRoomNameValidation hideMarkerValidation />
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
                <Button type="button" onClick={() => void continueToAlarmPanel()} disabled={busy || !markers.mainEntry}>
                  {busy ? "Saving..." : "Confirm main door and continue"}
                </Button>
              </div>
            </>
          ) : (
            <>
              <div>
                <h3>Alarm panel</h3>
                <p className={styles.muted}>
                  Mark the most logical point to install the alarm panel.
                </p>
              </div>
              <ul className={styles.markerList}>
                <li>
                  <span className={styles.markerDot} data-kind="board" />
                  Alarm panel: {formatCell(markers.electricBoard)}
                </li>
              </ul>
              <div className={styles.actions}>
                <Button type="button" onClick={approve} disabled={busy || !markers.electricBoard || !review}>
                  {busy ? "Generating..." : "Confirm panel and view diagnosis"}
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

function PlannerRunMissingPanel({ floorLabel }: { floorLabel: string }) {
  return (
    <div className={styles.reviewLayout}>
      <div className={styles.reviewHeader}>
        <div>
          <span className={styles.stepBadge}>Plan check</span>
          <h2>{floorLabel} still needs analysis.</h2>
          <p className={styles.muted}>
            Upload a file for every floor and run the floorplan analysis before validating the detected plan.
          </p>
        </div>
        <div className={styles.reviewStatusNeedsWork}>
          <strong>Analysis not started</strong>
          <span>Return to the floorplan upload step.</span>
        </div>
      </div>
      <section className={styles.reviewVisualCard}>
        <Alert tone="danger">This floor does not have a successful planner run yet.</Alert>
      </section>
    </div>
  );
}

function PlannerRunStatusPanel({
  failed,
  plannerRun,
}: {
  failed: boolean;
  plannerRun: PlannerRun | PlannerRunSummary | null;
}) {
  const progress = plannerRunProgressPercent(plannerRun);
  const phase = plannerRun?.phase ?? plannerRun?.status ?? "processing";

  return (
    <div className={styles.reviewLayout}>
      <div className={styles.reviewHeader}>
        <div>
          <span className={styles.stepBadge}>Plan check</span>
          <h2>{failed ? "Floorplan analysis failed." : "Analyzing floorplan."}</h2>
          <p className={styles.muted}>
            {failed
              ? plannerRun?.error_message ?? "The planner could not finish this floorplan."
              : "We are converting the upload into a reviewable floorplan matrix."}
          </p>
        </div>
        <div className={failed ? styles.reviewStatusNeedsWork : styles.reviewStatusGood}>
          <strong>{failed ? "Analysis stopped" : "Analysis running"}</strong>
          <span>{formatPlannerPhase(phase)}</span>
        </div>
      </div>
      <section className={styles.reviewVisualCard}>
        {failed ? (
          <Alert tone="danger">{plannerRun?.error_message ?? "Floorplan analysis failed."}</Alert>
        ) : (
          <div className={styles.matrixEmpty}>
            <Loading label="Analyzing floorplan" />
            <progress aria-label="Planner run progress" max={100} value={progress} />
            <span>{progress}% complete</span>
          </div>
        )}
      </section>
    </div>
  );
}

function RiskStep({
  actor,
  project,
  onError,
  onContinue,
}: StepProps & { onContinue: () => void }) {
  const [activeFloorId, setActiveFloorId] = useState(() => initialActiveFloorId(project));
  const [risk, setRisk] = useState<Risk | null>(null);
  const [busy, setBusy] = useState(false);

  const activeFloorRisk = useMemo(() => {
    if (!risk) return null;
    if (risk.floor_risks?.length && activeFloorId) {
      return risk.floor_risks.find((entry) => entry.floor_id === activeFloorId) ?? risk.floor_risks[0] ?? null;
    }
    return {
      floor_id: activeFloorId ?? "",
      floor_index: 0,
      review_id: risk.review_id,
      artifact_id: risk.artifact_id,
      summary_text: risk.summary_text,
      risk_overlay_url: risk.risk_overlay_url,
      legend: risk.legend,
      details: risk.details,
    };
  }, [activeFloorId, risk]);

  const riskReady =
    hasFloorScope(project) && (risk?.floor_risks?.length ?? 0) > 0
      ? (risk?.floor_risks?.length ?? 0) >= project.floors.length
      : Boolean(risk);

  useEffect(() => {
    let cancelled = false;

    async function loadRisk() {
      setBusy(true);
      onError(null);
      try {
        const nextRisk = await api.generateRisk(project.project_id, { regenerate: true }, projectAccess(project, actor));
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
      {showsFloorSwitcher(project) ? (
        <FloorReviewSwitcher
          floors={project.floors}
          activeFloorId={activeFloorId}
          onChange={setActiveFloorId}
        />
      ) : null}
      <div className={styles.riskWorkspace}>
        <section className={styles.reviewVisualCard}>
          <div className={styles.reviewVisualHeader}>
            <span>Baseline risk overlay</span>
            <small>{busy ? "Generating map" : activeFloorRisk ? "Ready" : "Waiting"}</small>
          </div>
          {activeFloorRisk?.risk_overlay_url ? (
            <VisualPanel
              title="Baseline risk overlay"
              description="Red areas are the zones that need the most attention."
              imageUrl={activeFloorRisk.risk_overlay_url}
            />
          ) : (
            <div className={styles.matrixEmpty}>{busy ? "Building risk map..." : "Risk map is not ready yet."}</div>
          )}
        </section>
        <aside className={styles.reviewTools}>
          <div>
            <h3>Diagnosis</h3>
            <p className={styles.muted}>{activeFloorRisk?.summary_text ?? "Preparing the risk diagnosis..."}</p>
          </div>
          {activeFloorRisk?.details.length ? (
            <ul className={styles.list}>
              {activeFloorRisk.details.slice(0, 3).map((detail) => (
                <li key={detail}>{detail}</li>
              ))}
            </ul>
          ) : null}
          <div className={styles.riskLegend}>
            <span><i data-risk="high" /> Highest exposure</span>
            <span><i data-risk="medium" /> Medium exposure</span>
            <span><span className={styles.markerDot} data-kind="main" /> Main entrance</span>
            <span><span className={styles.markerDot} data-kind="board" /> Alarm panel</span>
          </div>
          <div className={styles.actions}>
            <Button type="button" onClick={onContinue} disabled={!riskReady}>
              View protection plan
            </Button>
          </div>
        </aside>
      </div>
    </div>
  );
}

function ProposalStep({ actor, project, onError, onRefresh }: StepProps) {
  const [activeFloorId, setActiveFloorId] = useState(() => initialActiveFloorId(project));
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
        const generated = await api.generateProposals(project.project_id, projectAccess(project, actor));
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
      try {
        if (hasFloorScope(project) && activeFloorId) {
          const floorReview = await api.getFloorReview(
            project.project_id,
            activeFloorId,
            projectAccess(project, actor),
          );
          const bundleUrl = floorReview.artifacts.review_bundle_url;
          if (!bundleUrl) {
            if (!cancelled) {
              setBundle(null);
              setApprovedPatches([]);
            }
            return;
          }
          const response = await fetch(assetUrl(bundleUrl));
          if (!response.ok) throw new Error("Could not load approved matrix.");
          const nextBundle = (await response.json()) as ReviewBundle;
          if (!cancelled) {
            setBundle(nextBundle);
            setApprovedPatches(normalizePatches(floorReview.struct_patch_json));
          }
          return;
        }

        if (!reviewBundleUrl) {
          if (!cancelled) {
            setBundle(null);
            setApprovedPatches([]);
          }
          return;
        }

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
  }, [activeFloorId, actor, project, reviewApprovedUrl, reviewBundleUrl]);

  const previewProposal = proposals.find((proposal) => proposal.proposal_id === previewProposalId) ?? null;
  const floorFilteredProposal = useMemo(() => {
    if (!previewProposal || !hasFloorScope(project) || !activeFloorId) return previewProposal;
    return {
      ...previewProposal,
      devices: previewProposal.devices.filter(
        (device) => !device.floor_id || device.floor_id === activeFloorId,
      ),
    };
  }, [activeFloorId, previewProposal, project.floors.length]);
  const correctedStruct = useMemo(
    () => applyPatchesToStruct(bundle?.struct ?? null, approvedPatches),
    [bundle, approvedPatches],
  );
  const deviceRows = useMemo(
    () => (floorFilteredProposal ? proposalDeviceRows(floorFilteredProposal) : []),
    [floorFilteredProposal],
  );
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
      await api.selectProposal(project.project_id, proposal.proposal_id, projectAccess(project, actor));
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
      {showsFloorSwitcher(project) ? (
        <FloorReviewSwitcher
          floors={project.floors}
          activeFloorId={activeFloorId}
          onChange={setActiveFloorId}
        />
      ) : null}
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
                showRoomLayers={false}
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
  actor,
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
      .listProposals(project.project_id, projectAccess(project, actor))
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
        const nextSnapshot = await api.createKitPriceSnapshot(
          project.project_id,
          project.selected_proposal_id,
          projectAccess(project, actor),
        );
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
                showRoomLayers={false}
                showDeviceToggle={false}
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
  actor,
  project,
  snapshot,
  onError,
  onComplete,
}: StepProps & { snapshot: KitPriceSnapshot | null; onComplete: () => void }) {
  const [busy, setBusy] = useState(false);
  const [salesCheckout, setSalesCheckout] = useState<SalesCheckoutLink | null>(null);
  const [copyState, setCopyState] = useState<"idle" | "copied">("idle");

  async function createSellerCheckoutLink() {
    if (!snapshot) {
      onError("Create a valid price before checkout.");
      return;
    }
    if (!actor) {
      onError("Seller access is required to create a checkout link.");
      return;
    }

    setBusy(true);
    onError(null);
    try {
      const response = await api.createSalesCheckoutLink(actor, project.project_id, snapshot.kit_price_snapshot_id);
      setSalesCheckout(response);
      setCopyState("idle");
      void api.trackEvent("web_sales_checkout_link_created", { project_id: project.project_id });
    } catch (exc) {
      onError(messageFrom(exc, "Could not create checkout link."));
    } finally {
      setBusy(false);
    }
  }

  async function copySalesCheckoutLink() {
    if (!salesCheckout) return;

    try {
      await navigator.clipboard.writeText(salesCheckout.checkout.checkout_url);
      setCopyState("copied");
      onError(null);
    } catch (exc) {
      setCopyState("idle");
      onError(messageFrom(exc, "Could not copy checkout link."));
    }
  }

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
      const checkout = await api.createCheckoutSession(
        project.project_id,
        snapshot.kit_price_snapshot_id,
        {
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
        },
        projectAccess(project, actor),
      );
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

  if (project.entry_context === "assisted_sales") {
    return (
      <div className={styles.checkoutWorkspace}>
        <section className={styles.commandPanel}>
          <div className={styles.formIntro}>
            <h2>Checkout link</h2>
            <p className={styles.muted}>Create a link for the customer. No email is sent from the seller wizard yet.</p>
          </div>
          <Alert tone="info">The project customer and service address will be used for this checkout link.</Alert>
          {salesCheckout ? (
            <Alert tone="success">
              Checkout link ready: <a href={salesCheckout.checkout.checkout_url}>{salesCheckout.checkout.checkout_url}</a>
            </Alert>
          ) : null}
          <div className={styles.actions}>
            <Button type="button" onClick={() => void createSellerCheckoutLink()} disabled={busy || !snapshot}>
              {busy ? "Creating..." : salesCheckout ? "Refresh checkout link" : "Create checkout link"}
            </Button>
            {salesCheckout ? (
              <Button type="button" variant="quiet" onClick={() => void copySalesCheckoutLink()}>
                {copyState === "copied" ? "Copied" : "Copy link"}
              </Button>
            ) : null}
          </div>
        </section>
        <aside className={[styles.reviewTools, styles.checkoutMockPanel].join(" ")}>
          <div>
            <h3>Link delivery</h3>
            <p className={styles.muted}>Share the generated link manually with the customer.</p>
          </div>
          <div className={styles.total}>
            <span>Total proposal</span>
            <span>{snapshot ? formatCents(snapshot.total_cents, snapshot.currency) : "-"}</span>
          </div>
          {salesCheckout ? (
            <div className={styles.priceRow}>
              <span>Delivery</span>
              <strong>{salesCheckout.delivery.email_status === "not_sent" ? "Link only" : salesCheckout.delivery.email_status}</strong>
            </div>
          ) : null}
        </aside>
      </div>
    );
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

function FloorplanReference({
  imageUrl,
  mimeType,
  title = "Uploaded floorplan reference",
  missingLabel = "Upload preview unavailable.",
}: {
  imageUrl: string | null;
  mimeType: string | null;
  title?: string;
  missingLabel?: string;
}) {
  if (!imageUrl) {
    return (
      <div className={styles.reviewPlanFrame}>
        <div className={styles.reviewPlanMissing}>{missingLabel}</div>
      </div>
    );
  }

  const url = assetUrl(imageUrl);
  const isPdf = mimeType === "application/pdf" || /\.pdf($|\?)/i.test(imageUrl);

  return (
    <div className={styles.reviewPlanFrame}>
      {isPdf ? <iframe title={title} src={url} /> : <img alt={title} src={url} />}
    </div>
  );
}

function ReviewProblemList({
  review,
  hideRoomNameValidation = false,
  hideMarkerValidation = false,
}: {
  review: Review | null;
  hideRoomNameValidation?: boolean;
  hideMarkerValidation?: boolean;
}) {
  const validation = review?.validation;
  const checklist = (validation?.checklist ?? []).filter(
    (item) =>
      (!hideRoomNameValidation || !isRoomNameValidationItem(item)) &&
      (!hideMarkerValidation || !isMarkerValidationItem(item)),
  );
  const blockingErrors = (validation?.blocking_errors ?? []).filter(
    (message) =>
      (!hideRoomNameValidation || !isRoomNameValidationMessage(message)) &&
      (!hideMarkerValidation || !isMarkerValidationMessage(message)),
  );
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

function RoomNameProblemList({
  review,
  blockingErrors,
}: {
  review: Review | null;
  blockingErrors: string[];
}) {
  const checklist = (review?.validation.checklist ?? []).filter(isRoomNameValidationItem);
  const hasProblems = blockingErrors.length > 0 || checklist.some((item) => !item.ok);

  if (!review || (!hasProblems && !checklist.length)) return null;

  return (
    <section className={styles.reviewProblemPanel}>
      <div>
        <span className={styles.toolLabel}>Room checks</span>
        <strong>{hasProblems ? "Names to correct" : "Room names pass the checks"}</strong>
      </div>
      {blockingErrors.length ? (
        <ul className={styles.reviewProblemMessages}>
          {blockingErrors.map((message) => (
            <li key={message}>{message}</li>
          ))}
        </ul>
      ) : null}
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
    </section>
  );
}

type StepProps = {
  project: Project;
  actor: SalesActor | null;
  onError: (message: string | null) => void;
  onRefresh: (options?: RefreshOptions) => Promise<void>;
};

function SalesAccessRequired() {
  return (
    <main className={styles.wizardLoading}>
      <section className={[styles.commandPanel, styles.narrowPanel].join(" ")}>
        <div className={styles.formIntro}>
          <h2>Seller access required</h2>
          <p className={styles.muted}>Enter your seller role and email before opening assisted sales plans.</p>
        </div>
        <div className={styles.actions}>
          <Button type="button" onClick={() => window.location.assign("/vendedor-alarmas")}>
            Open seller start
          </Button>
        </div>
      </section>
    </main>
  );
}

function canonicalPlanPath(project: Project): string {
  return project.entry_context === "assisted_sales"
    ? `/vendedor-alarmas/plan/${project.project_id}`
    : `/cliente-final/plan/${project.project_id}`;
}

function projectAccess(project: Project, actor: SalesActor | null) {
  return {
    actor,
    entryContext: project.entry_context as EntryContext,
  };
}

async function reviewsForAllFloors(
  project: Project,
  access: ReturnType<typeof projectAccess>,
  stage: ReviewStage | "room-naming",
  activeReview: Review,
): Promise<Array<{ floorId: string; review: Review }>> {
  if (!hasFloorScope(project)) return [{ floorId: activeReview.floor_id ?? "", review: activeReview }];
  return Promise.all(
    project.floors.map(async (floor) => ({
      floorId: floor.floor_id,
      review:
        floor.floor_id === activeReview.floor_id
          ? activeReview
          : await api.getFloorReview(project.project_id, floor.floor_id, access, stage),
    })),
  );
}

function floorLabel(project: Project, floorId: string): string {
  return project.floors.find((floor) => floor.floor_id === floorId)?.label ?? "Another floor";
}

function currentStepForReviewStage(stage: ReviewStage): JourneyStep {
  return stage === "plan-validation" ? "plan-validation" : stage;
}

function reviewMarkerPayload(
  stage: ReviewStage,
  markers: ReviewMarkers,
  patches: ReviewPatch[],
  currentStep: JourneyStep,
): ReviewMarkerPayload {
  const payload: ReviewMarkerPayload = { current_step: currentStep };
  if (stage === "plan-validation") {
    payload.struct_patch_json = patches;
  } else if (stage === "main-entry") {
    payload.main_entry_json = markers.mainEntry;
  } else {
    payload.alarm_panel_location_json = markers.electricBoard;
    payload.electric_board_json = markers.electricBoard;
  }
  return payload;
}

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

function roomNameSaveStateLabel(state: ReviewSaveState): string {
  if (state === "saving") return "Saving names...";
  if (state === "saved") return "Names saved";
  if (state === "error") return "Save failed";
  return "Not saved yet";
}

function plannerRunIsSucceeded(run: PlannerRun | PlannerRunSummary): boolean {
  return run.status === "succeeded";
}

function plannerRunIsFailed(run: PlannerRun | PlannerRunSummary): boolean {
  return ["failed", "cancelled", "canceled"].includes(run.status);
}

function plannerRunIsActive(run: PlannerRun | PlannerRunSummary): boolean {
  return !plannerRunIsSucceeded(run) && !plannerRunIsFailed(run);
}

function plannerRunProgressPercent(run: PlannerRun | PlannerRunSummary | null): number {
  if (typeof run?.progress !== "number") return 0;
  return Math.max(0, Math.min(100, Math.round(run.progress * 100)));
}

function formatPlannerPhase(phase: string): string {
  return phase.replaceAll("_", " ");
}

function reviewDraftKey(markers: ReviewMarkers, patches: ReviewPatch[]): string {
  return JSON.stringify({
    mainEntry: markers.mainEntry,
    electricBoard: markers.electricBoard,
    patches,
  });
}

function roomDraftsFromReview(review: Review): RoomNameDraft[] {
  const savedNames = roomNameMapFromJson(review.room_names_json);
  return review.room_candidates.map((candidate) => ({
    room_key: candidate.room_key,
    name: savedNames.get(candidate.room_key) ?? candidate.name ?? "",
  }));
}

function roomNameMapFromJson(roomNamesJson: Array<Record<string, unknown>> | null): Map<string, string> {
  const names = new Map<string, string>();
  if (!Array.isArray(roomNamesJson)) return names;

  for (const item of roomNamesJson) {
    const roomKey = item.room_key;
    const name = item.name;
    if (typeof roomKey !== "string" || typeof name !== "string") continue;
    names.set(roomKey, name);
  }

  return names;
}

function roomNamesPayload(candidates: RoomCandidate[], drafts: RoomNameDraft[]): Array<Record<string, unknown>> {
  const namesByKey = new Map(drafts.map((draft) => [draft.room_key, draft.name]));
  return candidates.map((candidate) => ({
    room_key: candidate.room_key,
    source: candidate.source,
    raw_id: candidate.raw_id,
    name: namesByKey.get(candidate.room_key) ?? "",
  }));
}

function roomNamesDraftKey(drafts: RoomNameDraft[]): string {
  return JSON.stringify(
    drafts
      .map((draft) => ({ room_key: draft.room_key, name: draft.name }))
      .sort((left, right) => left.room_key.localeCompare(right.room_key)),
  );
}

function validateRoomNameDrafts(
  drafts: RoomNameDraft[],
  candidates: RoomCandidate[],
): {
  canContinue: boolean;
  errorsByRoom: Record<string, string[]>;
  namedRequiredCount: number;
  requiredCount: number;
} {
  const namesByKey = new Map(drafts.map((draft) => [draft.room_key, draft.name]));
  const errorsByRoom: Record<string, string[]> = {};
  const requiredCandidates = candidates.filter((candidate) => candidate.required);
  const namedRequiredCount = requiredCandidates.filter((candidate) =>
    Boolean(normalizeRoomName(namesByKey.get(candidate.room_key))),
  ).length;

  for (const candidate of requiredCandidates) {
    if (!normalizeRoomName(namesByKey.get(candidate.room_key))) {
      errorsByRoom[candidate.room_key] = ["Room name is required."];
    }
  }

  const byNormalizedName = new Map<string, string[]>();
  for (const candidate of candidates) {
    const normalizedName = normalizeRoomName(namesByKey.get(candidate.room_key)).toLowerCase();
    if (!normalizedName) continue;
    byNormalizedName.set(normalizedName, [...(byNormalizedName.get(normalizedName) ?? []), candidate.room_key]);
  }

  for (const roomKeys of byNormalizedName.values()) {
    if (roomKeys.length < 2) continue;
    for (const roomKey of roomKeys) {
      errorsByRoom[roomKey] = [...(errorsByRoom[roomKey] ?? []), "Room name must be unique."];
    }
  }

  return {
    canContinue: Object.keys(errorsByRoom).length === 0,
    errorsByRoom,
    namedRequiredCount,
    requiredCount: requiredCandidates.length,
  };
}


function roomNameFloorKey(project: Project, floorId: string | null | undefined): string {
  if (!hasFloorScope(project)) return "project";
  return floorId ?? initialActiveFloorId(project) ?? "project";
}

function roomReviewCacheFromList(project: Project, reviews: Review[]): Record<string, Review> {
  return reviews.reduce<Record<string, Review>>(
    (cache, review) => cacheRoomReview(project, cache, review, review.floor_id ?? null),
    {},
  );
}

function roomReviewCacheFromPairs(
  project: Project,
  reviews: Array<{ floorId: string; review: Review }>,
): Record<string, Review> {
  return reviews.reduce<Record<string, Review>>(
    (cache, item) => cacheRoomReview(project, cache, item.review, item.floorId),
    {},
  );
}

function cacheRoomReview(
  project: Project,
  current: Record<string, Review>,
  review: Review,
  fallbackFloorId: string | null | undefined,
): Record<string, Review> {
  return {
    ...current,
    [roomNameFloorKey(project, review.floor_id ?? fallbackFloorId)]: review,
  };
}

function appendRoomNameError(
  errorsByFloor: Record<string, Record<string, string[]>>,
  floorId: string,
  roomKey: string,
  message: string,
) {
  const floorErrors = errorsByFloor[floorId] ?? {};
  floorErrors[roomKey] = Array.from(new Set([...(floorErrors[roomKey] ?? []), message]));
  errorsByFloor[floorId] = floorErrors;
}

function validateProjectRoomNameDrafts(
  project: Project,
  floorReviews: Record<string, Review>,
  activeFloorId: string | null,
  activeReview: Review | null,
  activeDrafts: RoomNameDraft[],
): ProjectRoomNameValidation {
  const activeKey = roomNameFloorKey(project, activeReview?.floor_id ?? activeFloorId);
  const errorsByFloor: Record<string, Record<string, string[]>> = {};
  const blockingErrors: string[] = [];
  const incompleteFloorIds: string[] = [];
  let requiredCount = 0;
  let namedRequiredCount = 0;

  const entries = hasFloorScope(project)
    ? project.floors.map((floor) => {
        const isActiveFloor = floor.floor_id === activeKey;
        const floorReview = isActiveFloor && activeReview ? activeReview : floorReviews[floor.floor_id];
        return {
          floorId: floor.floor_id,
          floorLabel: floor.label,
          candidates: floorReview?.room_candidates ?? [],
          drafts: isActiveFloor && activeReview ? activeDrafts : floorReview ? roomDraftsFromReview(floorReview) : [],
          loaded: Boolean(floorReview),
        };
      })
    : [
        {
          floorId: activeKey,
          floorLabel: "Home",
          candidates: activeReview?.room_candidates ?? [],
          drafts: activeDrafts,
          loaded: Boolean(activeReview),
        },
      ];

  const namesByNormalized = new Map<
    string,
    Array<{ floorId: string; floorLabel: string; roomKey: string; areaLabel: string; displayName: string }>
  >();

  for (const entry of entries) {
    if (!entry.loaded) {
      incompleteFloorIds.push(entry.floorId);
      blockingErrors.push(`${entry.floorLabel} room names are still loading.`);
      continue;
    }

    const namesByKey = new Map(entry.drafts.map((draft) => [draft.room_key, draft.name]));
    const requiredCandidates = entry.candidates.filter((candidate) => candidate.required);
    let floorMissing = false;
    requiredCount += requiredCandidates.length;

    for (const candidate of requiredCandidates) {
      const normalizedName = normalizeRoomName(namesByKey.get(candidate.room_key));
      if (normalizedName) {
        namedRequiredCount += 1;
        continue;
      }
      floorMissing = true;
      appendRoomNameError(errorsByFloor, entry.floorId, candidate.room_key, "Room name is required.");
    }

    if (floorMissing) {
      incompleteFloorIds.push(entry.floorId);
      if (hasFloorScope(project)) {
        blockingErrors.push(`${entry.floorLabel} still needs required room names before continuing.`);
      }
    }

    for (const candidate of entry.candidates) {
      const displayName = normalizeRoomName(namesByKey.get(candidate.room_key));
      if (!displayName) continue;
      const normalizedName = displayName.toLowerCase();
      namesByNormalized.set(normalizedName, [
        ...(namesByNormalized.get(normalizedName) ?? []),
        {
          floorId: entry.floorId,
          floorLabel: entry.floorLabel,
          roomKey: candidate.room_key,
          areaLabel: roomCandidateLabel(candidate, entry.candidates),
          displayName,
        },
      ]);
    }
  }

  for (const group of namesByNormalized.values()) {
    if (group.length < 2) continue;
    const locations = group.map((item) => `${item.floorLabel} ${item.areaLabel}`).join(", ");
    blockingErrors.push(`Duplicate room name "${group[0].displayName}" is used by ${locations}.`);
    for (const item of group) {
      appendRoomNameError(
        errorsByFloor,
        item.floorId,
        item.roomKey,
        hasFloorScope(project) ? "Room name must be unique across floors." : "Room name must be unique.",
      );
    }
  }

  const currentFloorCanContinue = Object.keys(errorsByFloor[activeKey] ?? {}).length === 0;
  const nextIncompleteFloorId = incompleteFloorIds.find((floorId) => floorId !== activeKey) ?? null;

  return {
    canContinue: blockingErrors.length === 0 && Object.keys(errorsByFloor).length === 0,
    currentFloorCanContinue,
    errorsByFloor,
    blockingErrors: Array.from(new Set(blockingErrors)),
    nextIncompleteFloorId,
    namedRequiredCount,
    requiredCount,
  };
}

function roomNameFieldErrorsFromReview(review: Review | null): Record<string, string[]> {
  const errors: Record<string, string[]> = {};
  for (const [field, messages] of Object.entries(review?.validation.field_errors ?? {})) {
    const match = /^room_names_json\.(.+)\.name$/.exec(field);
    if (!match) continue;
    errors[match[1]] = messages;
  }
  return errors;
}

function mergeRoomNameErrors(
  localErrors: Record<string, string[]>,
  serverErrors: Record<string, string[]>,
): Record<string, string[]> {
  const merged: Record<string, string[]> = {};
  const roomKeys = new Set([...Object.keys(localErrors), ...Object.keys(serverErrors)]);
  for (const roomKey of roomKeys) {
    merged[roomKey] = Array.from(new Set([...(localErrors[roomKey] ?? []), ...(serverErrors[roomKey] ?? [])]));
  }
  return merged;
}

function roomNameBlockingErrors(review: Review): string[] {
  return (review.validation.blocking_errors ?? []).filter(isRoomNameValidationMessage);
}

function normalizeRoomName(name: string | undefined): string {
  return typeof name === "string" ? name.trim().split(/\s+/).filter(Boolean).join(" ") : "";
}

function roomCandidateLabel(candidate: RoomCandidate, candidates: RoomCandidate[]): string {
  const index = candidates.findIndex((item) => item.room_key === candidate.room_key);
  return `Area ${(index < 0 ? candidates.length : index) + 1}`;
}

function roomNamePlaceholder(index: number): string {
  const examples = ["e.g. Bedroom", "e.g. Kitchen", "e.g. Hallway", "e.g. Living room"];
  return examples[index % examples.length];
}

function reviewValidationText(item: ReviewValidationItem): string {
  if (item.ok) {
    const okMessages: Record<string, string> = {
      marker_main: "Front door marker is placed.",
      marker_board: "Alarm panel marker is placed.",
      struct_patches: "Your plan edits are valid.",
      main_door_cell: "Front door is on a door cell.",
      board_interior: "Alarm panel is inside the home.",
      main_entry_exterior: "Front door has an outdoor cell directly next to it.",
      no_interior: "The plan includes indoor space.",
      int_ext_adj: "Indoor and outdoor areas are separated.",
      exterior_island: "Outdoor areas connect correctly.",
      opening_adjacent_free: "Doors and windows touch indoor or outdoor space.",
      opening_geometry: "Door and window shapes look reasonable.",
      room_names_required: "Every required room has a name.",
      room_names_unique: "Room names are unique.",
      room_names_project_unique: "Room names are unique across all floors.",
      ground_floor_door_required: "Planta baja includes at least one door.",
    };
    return okMessages[item.id] ?? item.label;
  }

  const failMessages: Record<string, string> = {
    marker_main: "Place the front door marker on the main entrance door.",
    marker_board: "Place the alarm panel marker inside the home.",
    struct_patches: "One plan edit is outside the plan or uses an invalid cell type.",
    main_door_cell: "Move the front door marker to a cell marked as Door.",
    board_interior: "Move the alarm panel marker to an Interior cell.",
    main_entry_exterior: "Move the front door to a Door cell with Outdoor directly next to it.",
    no_interior: "Mark at least one room or indoor area as Interior.",
    int_ext_adj: "Some indoor cells touch outdoor cells directly. Add a wall, door, or window between them.",
    exterior_island: "An outdoor area appears trapped inside the home. Check if a patio or empty area was marked incorrectly.",
    opening_adjacent_free: "A door or window is isolated. It must touch an indoor or outdoor cell.",
    opening_geometry: "Check the highlighted doors or windows. The surrounding wall shape may need correction.",
    room_names_required: "Name every required room before continuing.",
    room_names_unique: "Use a different name for each room.",
    room_names_project_unique: "Use unique room names across all floors.",
    ground_floor_door_required: "Mark at least one door on Planta baja in Plan Check.",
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

function visibleReviewBlockingErrors(review: Review | null, stage: ReviewStage): string[] {
  const blockingErrors = review?.validation.blocking_errors ?? [];
  if (stage !== "plan-validation") return blockingErrors;
  // While validating/drawing the plan, the front door and alarm panel have not
  // been placed yet. Those checks belong to the main-entry / alarm-panel stages.
  return blockingErrors.filter(
    (message) => !isRoomNameValidationMessage(message) && !isMarkerValidationMessage(message),
  );
}

function isRoomNameValidationItem(item: ReviewValidationItem): boolean {
  return item.id.startsWith("room_names");
}

function isRoomNameValidationMessage(message: string): boolean {
  const normalized = message.toLowerCase();
  return normalized.includes("room name") || normalized.includes("room names");
}

const MARKER_VALIDATION_ITEM_IDS = new Set([
  "marker_main",
  "marker_board",
  "main_door_cell",
  "board_interior",
  "main_entry_exterior",
]);

function isMarkerValidationItem(item: ReviewValidationItem): boolean {
  return MARKER_VALIDATION_ITEM_IDS.has(item.id);
}

function isMarkerValidationMessage(message: string): boolean {
  return (
    message.startsWith("main_entry") ||
    message.startsWith("electric_board") ||
    message.startsWith("Main entry marker") ||
    message.startsWith("Main door marker") ||
    message.startsWith("Electric board marker") ||
    message.startsWith("Alarm panel marker")
  );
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

function isDrawnProject(
  project: Project,
  review: Review | null,
  activeFloorId: string | null = null,
): boolean {
  if (review?.floorplan_source === "drawn") return true;
  if (hasFloorScope(project) && activeFloorId) {
    const floor = project.floors.find((entry) => entry.floor_id === activeFloorId);
    return floor?.latest_planner_run?.pipeline_version === "drawn";
  }
  return project.latest_planner_run?.pipeline_version === "drawn";
}

function drawnStructKey(struct: number[][] | null): string {
  if (!struct?.length) return "";
  return JSON.stringify(struct);
}

function roomCellOps(cells: MatrixCell[]): Array<{ r: number; c: number; v: number }> {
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

function countStructCells(struct: number[][] | null, value: number): number {
  if (!struct?.length) return 0;
  return struct.reduce((sum, row) => sum + row.filter((cell) => cell === value).length, 0);
}

function hasExteriorAdjacentDoor(struct: number[][] | null): boolean {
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

function drawSubStepCopy(step: DrawSubStep, paintTool: PaintTool): string {
  if (step === 0) return "Drag rectangles to draw whole rooms (walls + inside) at once";
  if (step === 1) return "Drag lines to add internal walls";
  return instructionForMode("paint", paintTool);
}

function drawSubStepDescription(step: DrawSubStep): string {
  if (step === 0) {
    return "Drag a rectangle for each room: the Room tool draws the wall outline and fills the inside in one go.";
  }
  if (step === 1) {
    return "Add internal walls between rooms when needed. You can skip this step if rooms are already separated.";
  }
  return "Place doors and windows at real proportions. Door width sets the scale for the whole home.";
}

function drawSubStepGateMessage(step: DrawSubStep): string {
  if (step === 0) return "Paint at least one Inside cell to continue.";
  if (step === 2) return "Add at least one door touching Outside to continue.";
  return "";
}

function instructionForMode(mode: ReviewMode, paintTool: PaintTool): string {
  if (mode === "view") return "Review the detected layout";
  if (mode === "main_entry") return "Click the main door on the plan";
  if (mode === "electric_board") return "Click the alarm panel location";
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
