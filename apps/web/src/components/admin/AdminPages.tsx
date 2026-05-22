"use client";

import { FormEvent, ReactNode, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { clearAdminToken, getAdminToken, setAdminToken } from "@/lib/adminAuth";
import { formatCents } from "@/lib/money";
import type {
  AdminCheckoutSession,
  AdminOrderDetail,
  AdminOrderSummary,
  AdminProjectDetail,
  AdminProjectSummary,
  EmailAttempt,
  UUID,
} from "@/lib/types";
import { Alert, Button, Card, Field, Loading, SelectInput, TextInput } from "@/components/ui";
import styles from "./Admin.module.css";

const fulfillmentStatuses = ["new", "processing", "ready_to_schedule", "scheduled", "fulfilled", "cancelled"];

export function AdminLoginPage() {
  const router = useRouter();
  const search = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const token = String(new FormData(event.currentTarget).get("token") ?? "");
    try {
      await api.listAdminOrders(token);
      setAdminToken(token);
      router.push(search.get("next") ?? "/admin");
    } catch (exc) {
      setError(messageFrom(exc, "Invalid admin token."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page-shell">
      <Card>
        <form className={styles.form} onSubmit={submit}>
          <div>
            <div className={styles.eyebrow}>Admin access</div>
            <h1>Sign in to sales ops</h1>
            <p className={styles.muted}>Use the Phase 8 admin token. This only gates admin routes and APIs.</p>
          </div>
          {error ? <Alert tone="danger">{error}</Alert> : null}
          <Field label="Admin token">
            <TextInput name="token" required type="password" />
          </Field>
          <div className={styles.actions}>
            <Button disabled={busy}>{busy ? "Checking..." : "Open admin"}</Button>
          </div>
        </form>
      </Card>
    </main>
  );
}

export function AdminDashboard() {
  const [orders, setOrders] = useState<AdminOrderSummary[]>([]);
  const [projects, setProjects] = useState<AdminProjectSummary[]>([]);
  const state = useAdminLoader(async (token) => {
    const [orderData, projectData] = await Promise.all([
      api.listAdminOrders(token),
      api.listAdminProjects(token, {}),
    ]);
    setOrders(orderData.orders.slice(0, 5));
    setProjects(projectData.projects.slice(0, 5));
  });

  return (
    <AdminShell title="Sales admin" subtitle="Paid orders, project inspection, and assisted checkout handoff.">
      <AsyncState state={state} />
      <div className={styles.grid}>
        <Card>
          <h2>Paid orders</h2>
          <p className={styles.muted}>{orders.length} recent paid orders</p>
          <div className={styles.stack}>
            {orders.map((order) => (
              <a key={order.order_id} href={`/admin/orders/${order.order_id}`}>
                {order.order_number} · {order.customer.email ?? "No email"} ·{" "}
                {formatCents(order.total_cents, order.currency)}
              </a>
            ))}
          </div>
        </Card>
        <Card>
          <h2>Projects</h2>
          <p className={styles.muted}>{projects.length} recent projects</p>
          <div className={styles.stack}>
            {projects.map((project) => (
              <a key={project.project_id} href={`/admin/projects/${project.project_id}`}>
                {project.customer?.email ?? "Anonymous"} · {project.entry_context} · {project.status}
              </a>
            ))}
          </div>
        </Card>
      </div>
    </AdminShell>
  );
}

export function AdminOrdersPage() {
  const [orders, setOrders] = useState<AdminOrderSummary[]>([]);
  const state = useAdminLoader(async (token) => {
    const data = await api.listAdminOrders(token);
    setOrders(data.orders);
  });

  return (
    <AdminShell title="Paid orders" subtitle="Review payment, fulfillment, and email delivery state.">
      <AsyncState state={state} />
      <div className={styles.table}>
        <div className={[styles.row, styles.headRow].join(" ")}>
          <span>Order</span>
          <span>Customer</span>
          <span>Package</span>
          <span>Total</span>
          <span>Fulfillment</span>
          <span>Email</span>
        </div>
        {orders.map((order) => (
          <a className={styles.row} href={`/admin/orders/${order.order_id}`} key={order.order_id}>
            <strong>{order.order_number}</strong>
            <span>{order.customer.email ?? order.customer.full_name ?? "Unknown"}</span>
            <span>{order.selected_security_level}</span>
            <span>{formatCents(order.total_cents, order.currency)}</span>
            <StatusPill value={order.fulfillment_status} />
            <StatusPill value={order.email_status} />
          </a>
        ))}
      </div>
    </AdminShell>
  );
}

export function AdminOrderDetailPage({ orderId }: { orderId: UUID }) {
  const [order, setOrder] = useState<AdminOrderDetail | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const state = useAdminLoader(async (token) => {
    setOrder(await api.getAdminOrder(token, orderId));
  });

  async function updateFulfillment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = requireToken();
    if (!token || !order) return;
    const form = new FormData(event.currentTarget);
    const status = String(form.get("fulfillment_status") ?? "");
    const response = await api.updateAdminFulfillment(token, order.order_id, status);
    setOrder({ ...order, fulfillment_status: response.fulfillment_status });
    setNotice(`Fulfillment updated from ${response.previous_fulfillment_status} to ${response.fulfillment_status}.`);
  }

  async function resend() {
    const token = requireToken();
    if (!token || !order) return;
    const email = await api.resendAdminOrderConfirmation(token, order.order_id);
    setOrder({ ...order, email_attempts: [...order.email_attempts, email], email_status: email.status });
    setNotice(`Created ${email.status} email attempt for ${email.recipient_email}.`);
  }

  return (
    <AdminShell title={order?.order_number ?? "Order detail"} subtitle="Paid order details are read-only except fulfillment and email resend.">
      <AsyncState state={state} />
      {notice ? <Alert tone="success">{notice}</Alert> : null}
      {order ? (
        <div className={styles.detailGrid}>
          <div className={styles.stack}>
            <Card>
              <h2>Order</h2>
              <ul className={styles.kv}>
                <li>Payment: {order.payment_status}</li>
                <li>Total paid: {formatCents(order.total_cents, order.currency)}</li>
                <li>Selected proposal: {order.selected_security_level}</li>
                <li>Provider reference: {order.payment_provider_reference}</li>
              </ul>
            </Card>
            <Card>
              <h2>Kit line items</h2>
              <div className={styles.stack}>
                {order.line_items.map((item) => (
                  <div key={item.sku}>
                    <strong>{item.name}</strong> x {item.quantity} ·{" "}
                    {formatCents(item.subtotal_cents, order.currency)}
                  </div>
                ))}
              </div>
            </Card>
            <EmailAttempts emails={order.email_attempts} onResend={resend} />
          </div>
          <div className={styles.stack}>
            <Card>
              <h2>Fulfillment</h2>
              <form className={styles.form} onSubmit={updateFulfillment}>
                <Field label="Status">
                  <SelectInput name="fulfillment_status" defaultValue={order.fulfillment_status}>
                    {fulfillmentStatuses.map((status) => (
                      <option key={status} value={status}>
                        {status}
                      </option>
                    ))}
                  </SelectInput>
                </Field>
                <Button>Update status</Button>
              </form>
            </Card>
            <CustomerPropertyCard order={order} />
            <ArtifactList artifacts={order.artifacts} />
          </div>
        </div>
      ) : null}
    </AdminShell>
  );
}

export function AdminProjectsPage() {
  const [projects, setProjects] = useState<AdminProjectSummary[]>([]);
  const [filters, setFilters] = useState({ status: "", entry_context: "" });
  const state = useAdminLoader(async (token) => {
    const data = await api.listAdminProjects(token, {
      status: filters.status || undefined,
      entry_context: filters.entry_context || undefined,
    });
    setProjects(data.projects);
  }, [filters.status, filters.entry_context]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setFilters({
      status: String(form.get("status") ?? ""),
      entry_context: String(form.get("entry_context") ?? ""),
    });
  }

  return (
    <AdminShell title="Projects" subtitle="Filter and inspect self-serve and assisted projects.">
      <form className={styles.formGrid} onSubmit={submit}>
        <Field label="Status">
          <TextInput name="status" placeholder="priced, paid, review..." />
        </Field>
        <Field label="Entry context">
          <SelectInput name="entry_context" defaultValue="">
            <option value="">Any</option>
            <option value="self_serve">Self serve</option>
            <option value="assisted_sales">Assisted sales</option>
          </SelectInput>
        </Field>
        <Button>Apply filters</Button>
      </form>
      <AsyncState state={state} />
      <div className={styles.actions}>
        <a href="/admin/projects/new">Create assisted project</a>
      </div>
      <div className={styles.table}>
        <div className={[styles.row, styles.projectRow, styles.headRow].join(" ")}>
          <span>Customer</span>
          <span>Status</span>
          <span>Context</span>
          <span>Upload / run</span>
          <span>Proposals</span>
          <span>Order</span>
        </div>
        {projects.map((project) => (
          <a
            className={[styles.row, styles.projectRow].join(" ")}
            href={`/admin/projects/${project.project_id}`}
            key={project.project_id}
          >
            <strong>{project.customer?.email ?? "Anonymous"}</strong>
            <StatusPill value={project.status} />
            <span>{project.entry_context}</span>
            <span>
              {project.latest_upload?.validation_status ?? "no upload"} /{" "}
              {project.latest_planner_run?.status ?? "no run"}
            </span>
            <span>{project.proposal_count}</span>
            <span>{project.order?.order_number ?? "none"}</span>
          </a>
        ))}
      </div>
    </AdminShell>
  );
}

export function AdminProjectDetailPage({ projectId }: { projectId: UUID }) {
  const [project, setProject] = useState<AdminProjectDetail | null>(null);
  const [checkout, setCheckout] = useState<AdminCheckoutSession | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const state = useAdminLoader(async (token) => {
    setProject(await api.getAdminProject(token, projectId));
  });

  async function createCheckoutLink() {
    const token = requireToken();
    if (!token || !project) return;
    const response = await api.createAdminCheckoutLink(token, project.project_id);
    setCheckout({
      checkout_session_id: response.checkout.checkout_session_id,
      kit_price_snapshot_id: response.checkout.kit_price_snapshot_id,
      status: response.checkout.status,
      checkout_url: response.checkout.checkout_url,
      amount_cents: response.checkout.amount_cents,
      currency: response.checkout.currency,
      provider: response.checkout.provider,
      provider_session_id: response.checkout.provider_session_id,
      failure_reason: null,
      created_at: new Date().toISOString(),
    });
    setNotice("Checkout link created from the latest eligible draft price snapshot.");
  }

  return (
    <AdminShell title="Project detail" subtitle="Inspect uploads, planner runs, artifacts, review, proposals, checkout, and order.">
      <AsyncState state={state} />
      {notice ? <Alert tone="success">{notice}</Alert> : null}
      {checkout ? (
        <Alert tone="info">
          Share checkout link: <a href={checkout.checkout_url}>{checkout.checkout_url}</a>
        </Alert>
      ) : null}
      {project ? (
        <div className={styles.detailGrid}>
          <div className={styles.stack}>
            <Card>
              <h2>Project</h2>
              <ul className={styles.kv}>
                <li>Status: {project.status}</li>
                <li>Entry context: {project.entry_context}</li>
                <li>Selected level: {project.selected_security_level ?? "none"}</li>
                <li>Current step: {project.current_step ?? "none"}</li>
              </ul>
              <div className={styles.actions}>
                <Button onClick={createCheckoutLink} type="button" variant="secondary">
                  Create checkout link
                </Button>
              </div>
            </Card>
            <Timeline title="Uploads" rows={project.uploads.map((row) => `${row.original_filename} · ${row.validation_status}`)} />
            <Timeline title="Planner runs" rows={project.planner_runs.map((row) => `${row.status} · ${row.phase ?? "complete"}`)} />
            <Timeline title="Proposals" rows={project.proposals.map((row) => `${row.security_level} · ${row.status} · ${row.total_devices} devices`)} />
            <Timeline title="Checkout sessions" rows={project.checkout_sessions.map((row) => `${row.status} · ${formatCents(row.amount_cents, row.currency)} · ${row.checkout_url}`)} />
          </div>
          <div className={styles.stack}>
            <Card>
              <h2>Customer and property</h2>
              <ul className={styles.kv}>
                <li>{project.customer?.full_name ?? "No customer"}</li>
                <li>{project.customer?.email ?? "No email"}</li>
                <li>{project.property?.address_line1 ?? project.property?.city_area ?? "No address"}</li>
              </ul>
            </Card>
            <Card>
              <h2>Review</h2>
              <p>{project.review?.status ?? "No review"}</p>
              <p className={styles.muted}>Approved at: {project.review?.approved_at ?? "not approved"}</p>
            </Card>
            {project.order ? (
              <Card>
                <h2>Order</h2>
                <a href={`/admin/orders/${project.order.order_id}`}>{project.order.order_number}</a>
                <p>{formatCents(project.order.total_cents, project.order.currency)}</p>
              </Card>
            ) : null}
            <ArtifactList artifacts={project.artifacts} />
          </div>
        </div>
      ) : null}
    </AdminShell>
  );
}

export function AdminAssistedProjectPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const token = requireToken();
    if (!token) return;
    const form = new FormData(event.currentTarget);
    try {
      const project = await api.createAdminAssistedProject(token, {
        customer: {
          full_name: String(form.get("full_name") ?? ""),
          email: String(form.get("email") ?? ""),
          phone: String(form.get("phone") ?? ""),
        },
        property: {
          address_line1: String(form.get("address_line1") ?? ""),
          address_line2: String(form.get("address_line2") ?? ""),
          city: String(form.get("city") ?? ""),
          region: String(form.get("region") ?? ""),
          postal_code: String(form.get("postal_code") ?? ""),
          country: String(form.get("country") ?? "PT"),
        },
        property_type: String(form.get("property_type") ?? "unknown"),
        occupancy_type: String(form.get("occupancy_type") ?? "unknown"),
        objective: String(form.get("objective") ?? ""),
        city_area: String(form.get("city_area") ?? ""),
      });
      router.push(`/admin/projects/${project.project_id}`);
    } catch (exc) {
      setError(messageFrom(exc, "Could not create assisted project."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AdminShell title="Create assisted project" subtitle="Creates customer, property, and an assisted_sales project.">
      {error ? <Alert tone="danger">{error}</Alert> : null}
      <Card>
        <form className={styles.form} onSubmit={submit}>
          <div className={styles.formGrid}>
            <Field label="Customer name">
              <TextInput name="full_name" required />
            </Field>
            <Field label="Email">
              <TextInput name="email" required type="email" />
            </Field>
            <Field label="Phone">
              <TextInput name="phone" />
            </Field>
            <Field label="Address">
              <TextInput name="address_line1" required />
            </Field>
            <Field label="Address line 2">
              <TextInput name="address_line2" />
            </Field>
            <Field label="City">
              <TextInput name="city" />
            </Field>
            <Field label="Region">
              <TextInput name="region" />
            </Field>
            <Field label="Postal code">
              <TextInput name="postal_code" />
            </Field>
            <Field label="Country">
              <TextInput name="country" defaultValue="PT" />
            </Field>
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
            <Field label="City area">
              <TextInput name="city_area" />
            </Field>
          </div>
          <Field label="Objective">
            <TextInput name="objective" placeholder="prevent_intrusion" />
          </Field>
          <Button disabled={busy}>{busy ? "Creating..." : "Create assisted project"}</Button>
        </form>
      </Card>
    </AdminShell>
  );
}

function AdminShell({ children, title, subtitle }: { children: ReactNode; title: string; subtitle: string }) {
  function signOut() {
    clearAdminToken();
    window.location.assign("/admin/login");
  }

  return (
    <main className="page-shell">
      <div className={styles.shell}>
        <nav className={styles.nav}>
          <div className={styles.navLinks}>
            <a href="/admin">Dashboard</a>
            <a href="/admin/orders">Orders</a>
            <a href="/admin/projects">Projects</a>
            <a href="/admin/projects/new">New assisted project</a>
          </div>
          <Button onClick={signOut} type="button" variant="quiet">
            Sign out
          </Button>
        </nav>
        <header className={styles.header}>
          <div>
            <div className={styles.eyebrow}>Phase 8</div>
            <h1>{title}</h1>
            <p className={styles.muted}>{subtitle}</p>
          </div>
        </header>
        {children}
      </div>
    </main>
  );
}

function EmailAttempts({ emails, onResend }: { emails: EmailAttempt[]; onResend: () => Promise<void> }) {
  return (
    <Card>
      <h2>Email attempts</h2>
      <div className={styles.stack}>
        {emails.map((email) => (
          <div key={email.email_id}>
            <StatusPill value={email.status} />
            <p>{email.subject}</p>
            <p className={styles.muted}>{email.error_message ?? email.provider_message_id ?? email.created_at}</p>
          </div>
        ))}
      </div>
      <div className={styles.actions}>
        <Button onClick={onResend} type="button">
          Resend confirmation
        </Button>
      </div>
    </Card>
  );
}

function CustomerPropertyCard({ order }: { order: AdminOrderDetail }) {
  return (
    <Card>
      <h2>Customer and property</h2>
      <ul className={styles.kv}>
        <li>{order.customer.full_name ?? "No name"}</li>
        <li>{order.customer.email ?? "No email"}</li>
        <li>{order.customer.phone ?? "No phone"}</li>
        <li>{order.property.address_line1 ?? "No address"}</li>
        <li>{[order.property.city, order.property.postal_code, order.property.country].filter(Boolean).join(", ")}</li>
      </ul>
    </Card>
  );
}

function ArtifactList({ artifacts }: { artifacts: { artifact_id: UUID; kind: string; storage_uri: string }[] }) {
  return (
    <Card>
      <h2>Artifacts</h2>
      <div className={styles.stack}>
        {artifacts.map((artifact) => (
          <div className={styles.code} key={artifact.artifact_id}>
            <strong>{artifact.kind}</strong>
            <br />
            {artifact.storage_uri}
          </div>
        ))}
        {!artifacts.length ? <p className={styles.muted}>No artifacts yet.</p> : null}
      </div>
    </Card>
  );
}

function Timeline({ title, rows }: { title: string; rows: string[] }) {
  return (
    <Card>
      <h2>{title}</h2>
      <div className={styles.stack}>
        {rows.map((row) => (
          <p className={styles.muted} key={row}>
            {row}
          </p>
        ))}
        {!rows.length ? <p className={styles.muted}>None yet.</p> : null}
      </div>
    </Card>
  );
}

function StatusPill({ value }: { value: string }) {
  const tone = value === "failed" || value === "cancelled" ? styles.dangerPill : value === "sent" || value === "paid" ? styles.successPill : "";
  return <span className={[styles.pill, tone].filter(Boolean).join(" ")}>{value}</span>;
}

function AsyncState({ state }: { state: { loading: boolean; error: string | null } }) {
  if (state.loading) return <Loading label="Loading admin data" />;
  if (state.error) return <Alert tone="danger">{state.error}</Alert>;
  return null;
}

function useAdminLoader(load: (token: string) => Promise<void>, deps: unknown[] = []) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const token = getAdminToken();
    if (!token) {
      setLoading(false);
      setError("Admin token missing. Sign in again.");
      return;
    }
    setLoading(true);
    setError(null);
    load(token)
      .catch((exc) => setError(messageFrom(exc, "Could not load admin data.")))
      .finally(() => setLoading(false));
  }, deps);

  return { loading, error };
}

function requireToken(): string | null {
  const token = getAdminToken();
  if (!token) {
    window.location.assign("/admin/login");
    return null;
  }
  return token;
}

function messageFrom(exc: unknown, fallback: string): string {
  return exc instanceof Error ? exc.message : fallback;
}
