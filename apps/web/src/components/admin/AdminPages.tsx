"use client";

import { FormEvent, ReactNode, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { clearAdminToken, getAdminToken, setAdminToken } from "@/lib/adminAuth";
import { formatCents } from "@/lib/money";
import type {
  AdminCatalogIssue,
  AdminCatalogProduct,
  AdminArtifact,
  AdminCheckoutSession,
  AdminFulfillmentOrder,
  AdminFloorplanLink,
  AdminOrderFloorplans,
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

const navItems = [
  { href: "/admin", label: "Overview", code: "00", meta: "Ops" },
  { href: "/admin/catalog", label: "Catalog", code: "01", meta: "312" },
  { href: "/admin/orders", label: "Orders", code: "02", meta: "Paid" },
  { href: "/admin/fulfillment", label: "Fulfillment", code: "03", meta: "Queue" },
  { href: "/admin/projects", label: "Projects", code: "04", meta: "Plans" },
  { href: "/admin/projects/new", label: "Assist", code: "05", meta: "New" },
];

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
      <div className={styles.metricGrid}>
        <MetricCard href="/admin/orders" label="Paid orders" value={orders.length} caption="Recent paid orders loaded" />
        <MetricCard href="/admin/projects" label="Projects" value={projects.length} caption="Recent projects loaded" />
        <MetricCard href="/admin/fulfillment" label="Fulfillment" value="Queue" caption="Prepare paid customer kits" />
        <MetricCard href="/admin/catalog" label="Catalog" value="Prices" caption="Maintain sellable device pricing" />
      </div>
      <div className={styles.dashboardGrid}>
        <Card>
          <SectionTitle title="Recent paid orders" subtitle="Latest payment records with customer and amount." />
          <div className={styles.recordList}>
            {orders.map((order) => (
              <a className={styles.recordItem} key={order.order_id} href={`/admin/orders/${order.order_id}`}>
                <span className={styles.recordHeader}>
                  <strong>{order.order_number}</strong>
                  <StatusPill value={order.fulfillment_status} />
                </span>
                <span className={styles.recordMeta}>{order.customer.email ?? "No email"}</span>
                <span>{formatCents(order.total_cents, order.currency)}</span>
              </a>
            ))}
            {!orders.length && !state.loading ? <EmptyState label="No paid orders found." /> : null}
          </div>
        </Card>
        <Card>
          <SectionTitle title="Recent projects" subtitle="Project status, source context, and latest handoff state." />
          <div className={styles.recordList}>
            {projects.map((project) => (
              <a className={styles.recordItem} key={project.project_id} href={`/admin/projects/${project.project_id}`}>
                <span className={styles.recordHeader}>
                  <strong>{project.customer?.email ?? "Anonymous"}</strong>
                  <StatusPill value={project.status} />
                </span>
                <span className={styles.recordMeta}>{project.entry_context}</span>
                <span>
                  {project.latest_upload?.validation_status ?? "no upload"} /{" "}
                  {project.latest_planner_run?.status ?? "no run"}
                </span>
              </a>
            ))}
            {!projects.length && !state.loading ? <EmptyState label="No projects found." /> : null}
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
      <div className={styles.tablePanel}>
        <SectionTitle title="Orders" subtitle="Comparable payment, customer, package, and delivery status." />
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
        {!orders.length && !state.loading ? <EmptyState label="No paid orders found." /> : null}
      </div>
    </AdminShell>
  );
}

export function AdminFulfillmentPage() {
  const [orders, setOrders] = useState<AdminFulfillmentOrder[]>([]);
  const [filters, setFilters] = useState({ fulfillment_status: "" });
  const [selectedOrderId, setSelectedOrderId] = useState<UUID | null>(null);
  const state = useAdminLoader(async (token) => {
    const data = await api.listAdminFulfillmentOrders(token, {
      fulfillment_status: filters.fulfillment_status || undefined,
    });
    setOrders(data.orders);
  }, [filters.fulfillment_status]);

  useEffect(() => {
    if (!orders.length) {
      setSelectedOrderId(null);
      return;
    }
    if (!selectedOrderId || !orders.some((order) => order.order_id === selectedOrderId)) {
      setSelectedOrderId(orders[0].order_id);
    }
  }, [orders, selectedOrderId]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setFilters({ fulfillment_status: String(form.get("fulfillment_status") ?? "") });
  }

  const selectedOrder = orders.find((order) => order.order_id === selectedOrderId) ?? orders[0] ?? null;

  return (
    <AdminShell title="Fulfillment" subtitle="Paid customer orders with contact data and the kit to prepare.">
      <form className={[styles.formGrid, styles.filterPanel].join(" ")} onSubmit={submit}>
        <Field label="Fulfillment status">
          <SelectInput name="fulfillment_status" defaultValue={filters.fulfillment_status}>
            <option value="">Any paid order</option>
            {fulfillmentStatuses.map((status) => (
              <option key={status} value={status}>
                {status}
              </option>
            ))}
          </SelectInput>
        </Field>
        <Button>Apply filters</Button>
      </form>
      <AsyncState state={state} />
      <div className={styles.fulfillmentConsole}>
        <section className={styles.queuePanel} aria-label="Fulfillment order queue">
          <div className={styles.panelHeading}>
            <SectionTitle title="Order queue" subtitle="Select a paid order to inspect the dispatch packet." />
            <span className={styles.panelCount}>{orders.length}</span>
          </div>
          <div className={styles.queueList}>
            {orders.map((order, index) => (
              <button
                aria-pressed={selectedOrder?.order_id === order.order_id}
                className={styles.queueItem}
                key={order.order_id}
                onClick={() => setSelectedOrderId(order.order_id)}
                type="button"
              >
                <span className={styles.queueIndex}>{String(index + 1).padStart(2, "0")}</span>
                <span>
                  <strong>#{order.order_number}</strong>
                  <span>{order.customer.email ?? order.customer.full_name ?? "Unknown customer"}</span>
                </span>
                <StatusPill value={order.fulfillment_status} />
                <span>{order.line_items.length} items</span>
              </button>
            ))}
            {!orders.length && !state.loading ? <EmptyState label="No paid orders match this filter." /> : null}
          </div>
        </section>
        <aside className={styles.dispatchPanel} aria-label="Selected order dispatch detail">
          {selectedOrder ? (
            <>
              <div className={styles.dispatchHeader}>
                <span className={styles.eyebrow}>Dispatch packet</span>
                <h2>{selectedOrder.order_number}</h2>
                <StatusPill value={selectedOrder.fulfillment_status} />
              </div>
              <div className={styles.dispatchProgress} aria-label="Fulfillment progress">
                {["paid", "preparing", "packed", "handover", "delivered"].map((step, index) => (
                  <span className={index <= 1 ? styles.dispatchStepActive : undefined} key={step}>
                    {step}
                  </span>
                ))}
              </div>
              <div className={styles.fulfillmentSummary}>
                <div>
                  <strong>Customer</strong>
                  <p>{selectedOrder.customer.full_name ?? "No name"}</p>
                  <p>{selectedOrder.customer.phone ?? "No phone"}</p>
                  <p>{selectedOrder.customer.email ?? "No email"}</p>
                </div>
                <div>
                  <strong>Delivery / service address</strong>
                  <p>{selectedOrder.property.address_line1 ?? "No address"}</p>
                  <p>{[selectedOrder.property.city, selectedOrder.property.postal_code, selectedOrder.property.country].filter(Boolean).join(", ")}</p>
                </div>
              </div>
              <div className={styles.stack}>
                <strong>Elements to send</strong>
                {selectedOrder.line_items.map((item) => (
                  <div className={styles.lineItem} key={item.sku}>
                    <span>{item.name}</span>
                    <strong>x {item.quantity}</strong>
                  </div>
                ))}
              </div>
              <div className={styles.actions}>
                <a href={`/admin/orders/${selectedOrder.order_id}`}>Open order</a>
                <a href={`/admin/projects/${selectedOrder.project_id}`}>Open project</a>
              </div>
            </>
          ) : (
            <EmptyState label="Select an order to inspect its dispatch packet." />
          )}
        </aside>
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
              <SectionTitle title="Order" subtitle="Payment and package selection." />
              <DetailList
                items={[
                  { label: "Payment", value: <StatusPill value={order.payment_status} /> },
                  { label: "Total paid", value: formatCents(order.total_cents, order.currency) },
                  { label: "Selected proposal", value: order.selected_security_level },
                  { label: "Provider reference", value: order.payment_provider_reference },
                ]}
              />
            </Card>
            <FloorplanLinks floorplans={order.floorplans} />
            <Card>
              <SectionTitle title="Kit line items" subtitle="Physical devices included in this paid order." />
              <div className={styles.lineItemList}>
                {order.line_items.map((item) => (
                  <div className={styles.lineItem} key={item.sku}>
                    <span>
                      <strong>{item.name}</strong>
                      <span className={styles.recordMeta}>{item.device_type}</span>
                    </span>
                    <span>x {item.quantity}</span>
                    <strong>{formatCents(item.subtotal_cents, order.currency)}</strong>
                  </div>
                ))}
              </div>
            </Card>
            <EmailAttempts emails={order.email_attempts} onResend={resend} />
          </div>
          <div className={styles.stack}>
            <Card>
              <SectionTitle title="Fulfillment" subtitle="Operational status for scheduling and delivery." />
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
      <form className={[styles.formGrid, styles.filterPanel].join(" ")} onSubmit={submit}>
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
      <div className={styles.tablePanel}>
        <div className={styles.tablePanelHeader}>
          <SectionTitle title="Project inventory" subtitle="Follow customer project readiness from upload to order." />
          <a className={styles.textAction} href="/admin/projects/new">
            Create assisted project
          </a>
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
        {!projects.length && !state.loading ? <EmptyState label="No projects match this filter." /> : null}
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
    setNotice("Checkout link ready from the latest eligible price snapshot.");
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
              <SectionTitle title="Project" subtitle="Current commercial and planning state." />
              <DetailList
                items={[
                  { label: "Status", value: <StatusPill value={project.status} /> },
                  { label: "Entry context", value: project.entry_context },
                  { label: "Selected level", value: project.selected_security_level ?? "none" },
                  { label: "Current step", value: project.current_step ?? "none" },
                ]}
              />
              <div className={styles.actions}>
                <Button onClick={createCheckoutLink} type="button" variant="secondary">
                  Create checkout link
                </Button>
              </div>
            </Card>
            <Timeline
              title="Uploads"
              rows={project.uploads.map((row) => ({
                id: row.floorplan_upload_id,
                label: `${row.original_filename} · ${row.validation_status}`,
              }))}
            />
            <Timeline
              title="Planner runs"
              rows={project.planner_runs.map((row) => ({
                id: row.planner_run_id,
                label: `${row.status} · ${row.phase ?? "complete"}`,
              }))}
            />
            <Timeline
              title="Proposals"
              rows={project.proposals.map((row) => ({
                id: row.proposal_id,
                label: `${row.security_level} · ${row.status} · ${row.total_devices} devices`,
              }))}
            />
            <Timeline
              title="Checkout sessions"
              rows={project.checkout_sessions.map((row) => ({
                id: row.checkout_session_id,
                label: `${row.status} · ${formatCents(row.amount_cents, row.currency)} · ${row.checkout_url}`,
              }))}
            />
          </div>
          <div className={styles.stack}>
            <Card>
              <SectionTitle title="Customer and property" subtitle="Identity and location used for sales follow-up." />
              <DetailList
                items={[
                  { label: "Customer", value: project.customer?.full_name ?? "No customer" },
                  { label: "Email", value: project.customer?.email ?? "No email" },
                  { label: "Address", value: project.property?.address_line1 ?? project.property?.city_area ?? "No address" },
                ]}
              />
            </Card>
            <Card>
              <SectionTitle title="Review" subtitle="Human approval state for corrected plan data." />
              <DetailList
                items={[
                  { label: "Status", value: project.review ? <StatusPill value={project.review.status} /> : "No review" },
                  { label: "Approved at", value: project.review?.approved_at ?? "not approved" },
                ]}
              />
            </Card>
            {project.order ? (
              <Card>
                <SectionTitle title="Order" subtitle="Payment record linked to this project." />
                <DetailList
                  items={[
                    {
                      label: "Order",
                      value: <a className={styles.textAction} href={`/admin/orders/${project.order.order_id}`}>{project.order.order_number}</a>,
                    },
                    { label: "Total", value: formatCents(project.order.total_cents, project.order.currency) },
                  ]}
                />
              </Card>
            ) : null}
            <ArtifactList artifacts={project.artifacts} />
          </div>
        </div>
      ) : null}
    </AdminShell>
  );
}

export function AdminCatalogPage() {
  const [products, setProducts] = useState<AdminCatalogProduct[]>([]);
  const [issues, setIssues] = useState<AdminCatalogIssue[]>([]);
  const [currency, setCurrency] = useState("EUR");
  const [refreshKey, setRefreshKey] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const state = useAdminLoader(async (token) => {
    const data = await api.listAdminCatalog(token, currency);
    setProducts(data.products);
    setIssues(data.issues);
  }, [currency, refreshKey]);

  function refresh() {
    setRefreshKey((value) => value + 1);
  }

  async function createProduct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const target = event.currentTarget;
    const token = requireToken();
    if (!token) return;
    const form = new FormData(target);
    const price = String(form.get("unit_price_cents") ?? "").trim();
    setError(null);
    setNotice(null);
    try {
      await api.createAdminCatalogProduct(token, {
        sku: String(form.get("sku") ?? ""),
        device_type: String(form.get("device_type") ?? ""),
        name: String(form.get("name") ?? ""),
        description: String(form.get("description") ?? ""),
        category: String(form.get("category") ?? ""),
        currency,
        unit_price_cents: price ? Number(price) : undefined,
      });
      target.reset();
      setNotice("Product created.");
      refresh();
    } catch (exc) {
      setError(messageFrom(exc, "Could not create product."));
    }
  }

  async function createPrice(productId: UUID, event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const target = event.currentTarget;
    const token = requireToken();
    if (!token) return;
    const form = new FormData(target);
    setError(null);
    setNotice(null);
    try {
      await api.createAdminCatalogPrice(token, productId, {
        currency: String(form.get("currency") ?? currency),
        unit_price_cents: Number(form.get("unit_price_cents") ?? 0),
      });
      target.reset();
      setNotice("Price updated. Existing orders and price snapshots were not changed.");
      refresh();
    } catch (exc) {
      setError(messageFrom(exc, "Could not update price."));
    }
  }

  async function toggleProduct(product: AdminCatalogProduct) {
    const token = requireToken();
    if (!token) return;
    setError(null);
    setNotice(null);
    try {
      await api.updateAdminCatalogProduct(token, product.product_id, { active: !product.active });
      setNotice(product.active ? "Product deactivated." : "Product activated.");
      refresh();
    } catch (exc) {
      setError(messageFrom(exc, "Could not update product."));
    }
  }

  const activeProducts = products.filter((product) => product.active).length;
  const pricedProducts = products.filter((product) => product.active_prices.length || product.latest_price).length;

  return (
    <AdminShell title="Catalog" subtitle="Manage sellable alarm devices and the active prices used for new snapshots.">
      {notice ? <Alert tone="success">{notice}</Alert> : null}
      {error ? <Alert tone="danger">{error}</Alert> : null}
      <div className={styles.catalogConsole}>
        <Card className={styles.commandPanel}>
          <form className={styles.form} onSubmit={createProduct}>
            <SectionTitle title="Create product" subtitle="Add a sellable device and optional initial price." />
            <div className={styles.formGrid}>
              <Field label="SKU">
                <TextInput name="sku" required />
              </Field>
              <Field label="Planner device type">
                <TextInput name="device_type" placeholder="panel, keyboard, magnetic..." required />
              </Field>
              <Field label="Name">
                <TextInput name="name" required />
              </Field>
              <Field label="Category">
                <TextInput name="category" placeholder="sensor, control, siren" required />
              </Field>
              <Field label="Currency">
                <SelectInput name="currency" value={currency} onChange={(event) => setCurrency(event.currentTarget.value)}>
                  <option value="EUR">EUR</option>
                  <option value="USD">USD</option>
                </SelectInput>
              </Field>
              <Field label="Initial unit price">
                <PriceCentsInput currency={currency} key={`initial-price-${refreshKey}`} name="unit_price_cents" placeholderCents={3000} />
              </Field>
            </div>
            <Field label="Description">
              <TextInput name="description" />
            </Field>
            <Button>Create product</Button>
          </form>
        </Card>
        <aside className={styles.catalogInspector} aria-label="Catalog health">
          <div className={styles.inspectorHeader}>
            <span className={styles.eyebrow}>Catalog health</span>
            <strong>{currency}</strong>
          </div>
          <div className={styles.opsTiles}>
            <MetricTile label="Products" value={products.length} />
            <MetricTile label="Active" value={activeProducts} />
            <MetricTile label="Priced" value={pricedProducts} />
            <MetricTile label="Alerts" value={issues.length} tone={issues.length ? "danger" : undefined} />
          </div>
          {issues.length ? (
            <div className={styles.recordList}>
              {issues.map((issue) => (
                <Alert key={`${issue.code}-${issue.product_id ?? issue.device_type}`} tone="danger">
                  {issue.message}
                </Alert>
              ))}
            </div>
          ) : (
            <EmptyState label="No blocking catalog issues." />
          )}
        </aside>
      </div>
      <AsyncState state={state} />
      <div className={styles.tablePanel}>
        <SectionTitle title="Device catalog" subtitle="Active prices are used only for new snapshots and quotes." />
        <div className={styles.table}>
          <div className={[styles.row, styles.catalogRow, styles.headRow].join(" ")}>
            <span>Product</span>
            <span>Device type</span>
            <span>Active price</span>
            <span>Status</span>
            <span>New price</span>
            <span>Actions</span>
          </div>
          {products.map((product) => (
            <div className={[styles.row, styles.catalogRow].join(" ")} key={product.product_id}>
              <span>
                <strong>{product.name}</strong>
                <span className={styles.recordMeta}>{product.sku}</span>
              </span>
              <span>{product.device_type}</span>
              <span>{activePriceLabel(product)}</span>
              <StatusPill value={product.catalog_status} />
              <form className={styles.inlineForm} onSubmit={(event) => createPrice(product.product_id, event)}>
                <input name="currency" type="hidden" value={currency} />
                <PriceCentsInput
                  aria-label={`New price for ${product.sku}`}
                  currency={currency}
                  key={`${product.product_id}-${refreshKey}`}
                  name="unit_price_cents"
                  placeholderCents={3000}
                  required
                />
                <Button type="submit" variant="secondary">
                  Save price
                </Button>
              </form>
              <Button onClick={() => toggleProduct(product)} type="button" variant="quiet">
                {product.active ? "Deactivate" : "Activate"}
              </Button>
            </div>
          ))}
        </div>
        {!products.length && !state.loading ? <EmptyState label="No catalog products found." /> : null}
      </div>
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
  const [pathname, setPathname] = useState("");

  useEffect(() => {
    setPathname(window.location.pathname);
  }, []);

  function signOut() {
    clearAdminToken();
    window.location.assign("/admin/login");
  }

  const activeIndex = Math.max(0, navItems.findIndex((item) => isActiveNav(pathname, item.href)));
  const activeItem = navItems[activeIndex] ?? navItems[0];

  return (
    <main className={["page-shell", styles.adminPage].join(" ")}>
      <div className={styles.shell}>
        <nav className={styles.nav} aria-label="Admin sections">
          <a className={styles.navBrand} href="/admin">
            <span className={styles.navMenu} aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span>
              <strong>Floorplan</strong>
              <span>Operations</span>
            </span>
          </a>
          <div className={styles.navLinks}>
            {navItems.map((item) => (
              <a
                aria-current={isActiveNav(pathname, item.href) ? "page" : undefined}
                href={item.href}
                key={item.href}
              >
                <span className={styles.navCode}>{item.code}</span>
                <span className={styles.navLabel}>{item.label}</span>
                <span className={styles.navMeta}>{item.meta}</span>
              </a>
            ))}
          </div>
          <Button className={styles.signOut} onClick={signOut} type="button" variant="quiet">
            Sign out
          </Button>
        </nav>
        <div className={styles.sequenceBar} aria-hidden="true">
          {navItems.map((item, index) => (
            <span className={index <= activeIndex ? styles.sequenceBarActive : undefined} key={item.href} />
          ))}
        </div>
        <header className={styles.header}>
          <div>
            <div className={styles.eyebrow}>{activeItem.code} / {activeItem.label}</div>
            <h1>{title}</h1>
            <p className={styles.muted}>{subtitle}</p>
          </div>
          <div className={styles.headerPlate} aria-hidden="true">
            <span>{activeItem.meta}</span>
            <strong>{activeItem.code}</strong>
          </div>
        </header>
        {children}
      </div>
    </main>
  );
}

function MetricCard({ caption, href, label, value }: { caption: string; href: string; label: string; value: ReactNode }) {
  return (
    <a className={styles.metricCard} href={href}>
      <span className={styles.metricLabel}>{label}</span>
      <strong>{value}</strong>
      <span>{caption}</span>
    </a>
  );
}

function MetricTile({ label, tone, value }: { label: string; tone?: "danger"; value: ReactNode }) {
  return (
    <div className={[styles.metricTile, tone === "danger" ? styles.metricTileDanger : ""].filter(Boolean).join(" ")}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function SectionTitle({ subtitle, title }: { subtitle?: string; title: string }) {
  return (
    <div className={styles.sectionTitle}>
      <h2>{title}</h2>
      {subtitle ? <p>{subtitle}</p> : null}
    </div>
  );
}

function DetailList({ items }: { items: { label: string; value: ReactNode }[] }) {
  return (
    <dl className={styles.detailList}>
      {items.map((item) => (
        <div className={styles.detailItem} key={item.label}>
          <dt>{item.label}</dt>
          <dd>{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}

function EmptyState({ label }: { label: string }) {
  return <div className={styles.emptyState}>{label}</div>;
}

function isActiveNav(pathname: string, href: string) {
  if (href === "/admin") return pathname === href;
  return pathname === href || pathname.startsWith(`${href}/`);
}

function FloorplanLinks({ floorplans }: { floorplans: AdminOrderFloorplans }) {
  const links = [
    {
      key: "original",
      title: "Original plan",
      description: "Uploaded floorplan used for this order.",
      link: floorplans.original,
    },
    {
      key: "corrected",
      title: "Client-corrected plan",
      description: "Approved correction preview from review.",
      link: floorplans.corrected,
    },
    {
      key: "final",
      title: "Final device plan",
      description: "Approved package overlay with device placement.",
      link: floorplans.final_with_devices,
    },
  ];

  return (
    <Card>
      <SectionTitle title="Floorplans" subtitle="Open the source, corrected, and final device plans in a separate tab." />
      <div className={styles.assetGrid}>
        {links.map((item) => (
          <FloorplanLinkCard description={item.description} key={item.key} link={item.link} title={item.title} />
        ))}
      </div>
    </Card>
  );
}

function FloorplanLinkCard({
  description,
  link,
  title,
}: {
  description: string;
  link: AdminFloorplanLink | null;
  title: string;
}) {
  if (!link) {
    return (
      <div className={[styles.assetCard, styles.assetCardMissing].join(" ")}>
        <strong>{title}</strong>
        <span>{description}</span>
        <span className={styles.recordMeta}>Not available yet</span>
      </div>
    );
  }

  return (
    <a className={styles.assetCard} href={assetUrl(link.url)} rel="noreferrer" target="_blank">
      <strong>{title}</strong>
      <span>{description}</span>
      <span className={styles.recordMeta}>{link.mime_type ?? link.kind}</span>
    </a>
  );
}

function EmailAttempts({ emails, onResend }: { emails: EmailAttempt[]; onResend: () => Promise<void> }) {
  return (
    <Card>
      <SectionTitle title="Email attempts" subtitle="Delivery attempts and provider feedback for confirmation emails." />
      <div className={styles.recordList}>
        {emails.map((email) => (
          <article className={styles.recordItem} key={email.email_id}>
            <span className={styles.recordHeader}>
              <strong>{email.kind}</strong>
              <StatusPill value={email.status} />
            </span>
            <span className={styles.recordMeta}>{email.recipient_email}</span>
            <span>{email.subject}</span>
            <span className={styles.recordMeta}>{email.error_message ?? email.provider_message_id ?? email.created_at}</span>
          </article>
        ))}
        {!emails.length ? <EmptyState label="No email attempts yet." /> : null}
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
      <SectionTitle title="Customer and property" subtitle="Contact details and delivery/service address." />
      <DetailList
        items={[
          { label: "Customer", value: order.customer.full_name ?? "No name" },
          { label: "Email", value: order.customer.email ?? "No email" },
          { label: "Phone", value: order.customer.phone ?? "No phone" },
          { label: "Address", value: order.property.address_line1 ?? "No address" },
          { label: "Location", value: [order.property.city, order.property.postal_code, order.property.country].filter(Boolean).join(", ") || "No location" },
        ]}
      />
    </Card>
  );
}

function ArtifactList({ artifacts }: { artifacts: AdminArtifact[] }) {
  return (
    <Card>
      <SectionTitle title="Artifacts" subtitle="Generated files and storage references for audit/debug work." />
      <div className={styles.recordList}>
        {artifacts.map((artifact) => (
          <article className={styles.recordItem} key={artifact.artifact_id}>
            <strong>{artifact.kind}</strong>
            <a className={styles.textAction} href={assetUrl(artifact.url)} rel="noreferrer" target="_blank">
              Open artifact
            </a>
            <code className={styles.code}>{artifact.storage_uri}</code>
          </article>
        ))}
        {!artifacts.length ? <EmptyState label="No artifacts yet." /> : null}
      </div>
    </Card>
  );
}

type TimelineRow = {
  id: string;
  label: string;
};

function Timeline({ title, rows }: { title: string; rows: TimelineRow[] }) {
  return (
    <Card>
      <SectionTitle title={title} subtitle="Latest records in this project stage." />
      <ol className={styles.timelineList}>
        {rows.length ? (
          rows.map((row) => (
            <li className={styles.timelineItem} key={row.id}>
              <span aria-hidden="true" className={styles.timelineMarker} />
              <span>{row.label}</span>
            </li>
          ))
        ) : (
          <li className={styles.emptyState}>None yet.</li>
        )}
      </ol>
    </Card>
  );
}

function activePriceLabel(product: AdminCatalogProduct) {
  const price = product.active_prices[0] ?? product.latest_price;
  if (!price) return "No price";
  const label = formatCents(price.unit_price_cents, price.currency);
  return price.active ? label : `${label} (inactive)`;
}

function PriceCentsInput({
  "aria-label": ariaLabel,
  currency,
  name,
  placeholderCents,
  required,
}: {
  "aria-label"?: string;
  currency: string;
  name: string;
  placeholderCents?: number;
  required?: boolean;
}) {
  const [cents, setCents] = useState("");
  const displayValue = cents ? formatCents(Number(cents), currency) : "";
  const placeholder = placeholderCents === undefined ? undefined : formatCents(placeholderCents, currency);

  return (
    <>
      <input name={name} type="hidden" value={cents} />
      <TextInput
        aria-label={ariaLabel}
        autoComplete="off"
        inputMode="numeric"
        onChange={(event) => setCents(parseCentsInput(event.currentTarget.value))}
        placeholder={placeholder}
        required={required}
        type="text"
        value={displayValue}
      />
    </>
  );
}

function parseCentsInput(value: string) {
  return value.replace(/\D/g, "").replace(/^0+(?=\d)/, "");
}

function StatusPill({ value }: { value: string }) {
  const normalized = value.toLowerCase();
  const tone =
    normalized === "failed" || normalized === "cancelled" || normalized === "out"
      ? styles.dangerPill
      : ["sent", "paid", "ready", "active", "fulfilled"].includes(normalized)
        ? styles.successPill
        : ["new", "processing", "scheduled", "ready_to_schedule", "priced"].includes(normalized)
          ? styles.infoPill
          : "";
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

function assetUrl(path: string): string {
  if (/^(https?:|blob:|data:)/.test(path)) return path;

  const base = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api").replace(/\/$/, "");
  const origin = base.endsWith("/api") ? base.slice(0, -4) : base;
  return `${origin}${path.startsWith("/") ? path : `/${path}`}`;
}
