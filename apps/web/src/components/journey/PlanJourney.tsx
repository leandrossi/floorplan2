"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { stepForProject, type JourneyStep } from "@/lib/flow";
import { formatCents } from "@/lib/money";
import type { KitPriceSnapshot, Project, Proposal, Risk, Review, UUID } from "@/lib/types";
import { Alert, Button, Card, Field, Loading, SelectInput, Stepper, TextInput } from "@/components/ui";
import styles from "./Journey.module.css";

type PlanJourneyProps = {
  projectId: UUID;
};

export function PlanJourney({ projectId }: PlanJourneyProps) {
  const [project, setProject] = useState<Project | null>(null);
  const [currentStep, setCurrentStep] = useState<JourneyStep>("qualification");
  const [snapshot, setSnapshot] = useState<KitPriceSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function refresh() {
    const nextProject = await api.getProject(projectId);
    setProject(nextProject);
    setCurrentStep(stepForProject(nextProject));
  }

  useEffect(() => {
    refresh()
      .catch((exc) => setError(exc instanceof Error ? exc.message : "Could not load this plan."))
      .finally(() => setLoading(false));
  }, [projectId]);

  const summary = useMemo(() => {
    if (!project) return "Loading your protection plan.";
    if (project.status === "paid") return "Your order is confirmed.";
    return "Complete each step to reach a backend-priced checkout.";
  }, [project]);

  if (loading) return <Loading label="Loading plan" />;
  if (!project) return <Alert tone="danger">{error ?? "Plan not found."}</Alert>;

  return (
    <main className="page-shell">
      <header className={styles.shellHeader}>
        <div>
          <div className={styles.eyebrow}>Self-serve plan</div>
          <h1>Your home protection plan</h1>
          <p className={styles.muted}>{summary}</p>
        </div>
        <Card>
          <strong>Status</strong>
          <p className={styles.muted}>{project.status}</p>
        </Card>
      </header>

      <Stepper current={currentStep} />
      {error ? <Alert tone="danger">{error}</Alert> : null}

      <div className={styles.stepGrid}>
        <Card>
          <StepRouter
            project={project}
            step={currentStep}
            snapshot={snapshot}
            onSnapshot={setSnapshot}
            onStep={setCurrentStep}
            onError={setError}
            onRefresh={refresh}
          />
        </Card>
        <Card>
          <h2>Backend-owned state</h2>
          <p className={styles.muted}>
            This web app renders the API state directly. Pricing comes from `kit_price_snapshots`, checkout
            redirects use `checkout_sessions`, and confirmation waits for a paid order.
          </p>
          <ul className={styles.list}>
            <li>Project ID: {project.project_id}</li>
            <li>Selected level: {project.selected_security_level ?? "Not selected"}</li>
            <li>Current API step: {project.current_step ?? "None"}</li>
          </ul>
        </Card>
      </div>
    </main>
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
  onRefresh: () => Promise<void>;
}) {
  const common = { project, onError, onRefresh };
  if (step === "qualification") return <QualificationStep {...common} />;
  if (step === "upload") return <UploadStep {...common} />;
  if (step === "analysis") return <AnalysisStep {...common} />;
  if (step === "review") return <ReviewStep {...common} />;
  if (step === "risk") return <RiskStep {...common} />;
  if (step === "proposals") return <ProposalStep {...common} />;
  if (step === "price") {
    return (
      <PriceStep
        {...common}
        snapshot={snapshot}
        onSnapshot={onSnapshot}
        onContinue={() => onStep("checkout")}
      />
    );
  }
  if (step === "checkout") {
    return <CheckoutStep {...common} snapshot={snapshot} />;
  }
  return (
    <div>
      <h2>Confirmed</h2>
      <p className={styles.muted}>Your payment is confirmed by the backend order state.</p>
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
    <form className={styles.form} onSubmit={submit}>
      <h2>Tell us enough to start.</h2>
      <p className={styles.muted}>No account required. These fields help frame the recommendation.</p>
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
      <div className={styles.actions}>
        <Button>Continue to upload</Button>
      </div>
    </form>
  );
}

function UploadStep({ project, onError, onRefresh }: StepProps) {
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);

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
      await onRefresh();
    } catch (exc) {
      onError(messageFrom(exc, "Upload failed. Check the file type and try again."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className={styles.form} onSubmit={submit}>
      <h2>Upload your floorplan.</h2>
      <p className={styles.muted}>PNG, JPEG, or PDF files are passed to the backend upload API.</p>
      <Field label="Floorplan file">
        <TextInput
          accept="image/png,image/jpeg,application/pdf"
          type="file"
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
        />
      </Field>
      <div className={styles.actions}>
        <Button disabled={busy}>{busy ? "Analyzing..." : "Upload and analyze"}</Button>
      </div>
    </form>
  );
}

function AnalysisStep({ project, onRefresh }: StepProps) {
  const run = project.latest_planner_run;
  return (
    <div>
      <h2>Analysis</h2>
      {run?.status === "failed" ? (
        <Alert tone="danger">{run.error_message ?? "Analysis failed. Upload a cleaner plan and retry."}</Alert>
      ) : (
        <Alert tone="success">Analysis status: {run?.status ?? "waiting"}</Alert>
      )}
      <p className={styles.muted}>When the backend run succeeds, continue to guided review.</p>
      <div className={styles.actions}>
        <Button onClick={onRefresh}>Refresh status</Button>
      </div>
    </div>
  );
}

function ReviewStep({ project, onError, onRefresh }: StepProps) {
  const [review, setReview] = useState<Review | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api
      .getReview(project.project_id)
      .then(setReview)
      .catch((exc) => onError(messageFrom(exc, "Review is not ready yet.")));
  }, [project.project_id, onError]);

  async function approve() {
    setBusy(true);
    onError(null);
    try {
      const saved = await api.saveReviewMarkers(project.project_id);
      if (saved.validation.blocking_errors.length) {
        onError(saved.validation.blocking_errors.join(" "));
        return;
      }
      await api.approveReview(project.project_id);
      void api.trackEvent("web_review_approved", { project_id: project.project_id });
      await onRefresh();
    } catch (exc) {
      onError(messageFrom(exc, "Review approval is blocked."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2>Guided review</h2>
      <p className={styles.muted}>Confirm the required markers before the proposal is generated.</p>
      {review?.artifacts.review_preview_url ? (
        <a href={review.artifacts.review_preview_url} target="_blank">
          Open review preview
        </a>
      ) : null}
      {review?.validation.blocking_errors.length ? (
        <Alert tone="danger">{review.validation.blocking_errors.join(" ")}</Alert>
      ) : null}
      <div className={styles.actions}>
        <Button onClick={approve} disabled={busy}>
          {busy ? "Approving..." : "Use suggested markers and approve"}
        </Button>
      </div>
    </div>
  );
}

function RiskStep({ project, onError, onRefresh }: StepProps) {
  const [risk, setRisk] = useState<Risk | null>(null);
  const [busy, setBusy] = useState(false);

  async function generate() {
    setBusy(true);
    onError(null);
    try {
      const nextRisk = await api.generateRisk(project.project_id);
      setRisk(nextRisk);
      void api.trackEvent("web_risk_generated", { project_id: project.project_id });
      await onRefresh();
    } catch (exc) {
      onError(messageFrom(exc, "Could not generate risk story."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2>Risk story</h2>
      <p className={styles.muted}>{risk?.summary_text ?? "Generate the customer-facing risk summary."}</p>
      {risk?.risk_overlay_url ? (
        <a href={risk.risk_overlay_url} target="_blank">
          Open risk overlay
        </a>
      ) : null}
      <div className={styles.actions}>
        <Button onClick={generate} disabled={busy}>
          {busy ? "Generating..." : "Generate risk story"}
        </Button>
      </div>
    </div>
  );
}

function ProposalStep({ project, onError, onRefresh }: StepProps) {
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [busy, setBusy] = useState(false);

  async function load() {
    setBusy(true);
    onError(null);
    try {
      const generated = await api.generateProposals(project.project_id);
      setProposals(generated.proposals);
    } catch (exc) {
      onError(messageFrom(exc, "Could not load proposals."));
    } finally {
      setBusy(false);
    }
  }

  async function select(proposal: Proposal) {
    onError(null);
    try {
      await api.selectProposal(project.project_id, proposal.proposal_id);
      void api.trackEvent("web_proposal_selected", {
        project_id: project.project_id,
        security_level: proposal.security_level,
      });
      await onRefresh();
    } catch (exc) {
      onError(messageFrom(exc, "Could not select proposal."));
    }
  }

  return (
    <div>
      <h2>Choose a protection level.</h2>
      <p className={styles.muted}>Each card is generated by the backend planner and selected by proposal ID.</p>
      <div className={styles.actions}>
        <Button onClick={load} disabled={busy}>
          {busy ? "Loading..." : "Load proposals"}
        </Button>
      </div>
      <div className={styles.proposalGrid}>
        {proposals.map((proposal) => (
          <article
            key={proposal.proposal_id}
            className={[styles.proposal, proposal.is_recommended ? styles.proposalSelected : ""]
              .filter(Boolean)
              .join(" ")}
          >
            <h3>
              {proposal.label} {proposal.is_recommended ? "(recommended)" : ""}
            </h3>
            <p className={styles.muted}>{proposal.simple_explanation ?? proposal.summary_text}</p>
            <p>{proposal.total_devices} devices</p>
            <Button type="button" onClick={() => select(proposal)}>
              Select {proposal.label}
            </Button>
          </article>
        ))}
      </div>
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

  async function createPrice() {
    if (!project.selected_proposal_id) {
      onError("Select a proposal before pricing.");
      return;
    }
    setBusy(true);
    onError(null);
    try {
      const nextSnapshot = await api.createKitPriceSnapshot(project.project_id, project.selected_proposal_id);
      onSnapshot(nextSnapshot);
      void api.trackEvent("web_price_snapshot_viewed", { project_id: project.project_id });
    } catch (exc) {
      onError(messageFrom(exc, "Could not create final kit price."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2>Final kit price</h2>
      <p className={styles.muted}>Prices are rendered exactly from the backend snapshot. No frontend totals.</p>
      <div className={styles.actions}>
        <Button onClick={createPrice} disabled={busy}>
          {busy ? "Pricing..." : "Create final price"}
        </Button>
      </div>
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
    </div>
  );
}

function CheckoutStep({ project, snapshot, onError }: StepProps & { snapshot: KitPriceSnapshot | null }) {
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!snapshot) {
      onError("Create a valid backend price snapshot before checkout.");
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
      window.location.assign(checkout.checkout_url);
    } catch (exc) {
      onError(messageFrom(exc, "Could not create checkout session."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className={styles.form} onSubmit={submit}>
      <h2>Checkout details</h2>
      <p className={styles.muted}>The backend will create a provider checkout session for the snapshot total.</p>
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
      <div className={styles.actions}>
        <Button disabled={busy || !snapshot}>{busy ? "Creating checkout..." : "Go to secure checkout"}</Button>
      </div>
    </form>
  );
}

type StepProps = {
  project: Project;
  onError: (message: string | null) => void;
  onRefresh: () => Promise<void>;
};

function messageFrom(exc: unknown, fallback: string): string {
  return exc instanceof Error ? exc.message : fallback;
}
