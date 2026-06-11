"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { clearSalesActor, getSalesActor, setSalesActor, type SalesActor } from "@/lib/salesAuth";
import type { AdminProjectSummary } from "@/lib/types";
import { Alert, Button, Field, Loading, SelectInput, TextInput } from "@/components/ui";
import styles from "./Journey.module.css";

export function SalesEntryPage() {
  const router = useRouter();
  const [actor, setActor] = useState<SalesActor | null>(null);
  const [projects, setProjects] = useState<AdminProjectSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loadingProjects, setLoadingProjects] = useState(false);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    const savedActor = getSalesActor();
    setActor(savedActor);
    if (savedActor) {
      void loadProjects(savedActor);
    }
  }, []);

  async function loadProjects(nextActor = actor) {
    if (!nextActor) return;
    setLoadingProjects(true);
    setError(null);
    try {
      const response = await api.listSalesProjects(nextActor);
      setProjects(response.projects);
    } catch (exc) {
      setError(messageFrom(exc, "Could not load assisted projects."));
    } finally {
      setLoadingProjects(false);
    }
  }

  function saveAccess(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const role = String(form.get("role") ?? "sales");
    const email = String(form.get("email") ?? "").trim();
    if (role !== "sales") {
      setError("Seller wizard access must use the sales role.");
      return;
    }
    if (!email) {
      setError("Enter the seller email.");
      return;
    }

    const nextActor: SalesActor = { role: "sales", email };
    setSalesActor(nextActor);
    setActor(nextActor);
    void loadProjects(nextActor);
  }

  function signOut() {
    clearSalesActor();
    setActor(null);
    setProjects([]);
  }

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!actor) {
      setError("Save seller access before creating an assisted project.");
      return;
    }

    setCreating(true);
    setError(null);
    const form = new FormData(event.currentTarget);
    try {
      const project = await api.createSalesAssistedProject(actor, {
        customer: {
          full_name: String(form.get("full_name") ?? ""),
          email: String(form.get("email") ?? ""),
          phone: String(form.get("phone") ?? ""),
        },
        property: {
          address_line1: String(form.get("address_line1") ?? ""),
          city: String(form.get("city") ?? ""),
          postal_code: String(form.get("postal_code") ?? ""),
          country: String(form.get("country") ?? "PT"),
        },
        property_type: String(form.get("property_type") ?? "house"),
        occupancy_type: String(form.get("occupancy_type") ?? "main_residence"),
        objective: String(form.get("objective") ?? "prevent_intrusion"),
        city_area: String(form.get("city_area") ?? ""),
      });
      router.push(`/vendedor-alarmas/plan/${project.project_id}`);
    } catch (exc) {
      setError(messageFrom(exc, "Could not create assisted project."));
    } finally {
      setCreating(false);
    }
  }

  return (
    <main className={styles.salesPage}>
      <div className={styles.salesShell}>
        <nav className={styles.landingNav} aria-label="Seller">
          <a className={styles.landingBrand} href="/vendedor-alarmas">
            <span className={styles.landingMenu} aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span>
              <strong>Floorplan</strong>
              <span>Seller wizard</span>
            </span>
          </a>
          <div className={styles.landingNavMeta}>
            <span>Assisted sales</span>
            {actor ? (
              <button className={styles.salesNavButton} type="button" onClick={signOut}>
                Sign out
              </button>
            ) : null}
          </div>
        </nav>

        {error ? <Alert tone="danger">{error}</Alert> : null}

        <div className={styles.salesGrid}>
          <section className={styles.commandPanel}>
            <form className={styles.form} onSubmit={saveAccess}>
              <div className={styles.formIntro}>
                <h1>Seller access</h1>
                <p className={styles.muted}>Use the sales role and seller email for assisted projects.</p>
              </div>
              <div className={styles.formGrid}>
                <Field label="Role">
                  <SelectInput name="role" defaultValue={actor?.role ?? "sales"}>
                    <option value="sales">sales</option>
                  </SelectInput>
                </Field>
                <Field label="Seller email">
                  <TextInput name="email" defaultValue={actor?.email ?? ""} required type="email" />
                </Field>
              </div>
              <div className={styles.actions}>
                <Button>Save access</Button>
                <Button type="button" variant="quiet" onClick={() => void loadProjects()} disabled={!actor}>
                  Refresh projects
                </Button>
              </div>
            </form>
          </section>

          <section className={styles.commandPanel}>
            <div className={styles.formIntro}>
              <h2>Open assisted project</h2>
              <p className={styles.muted}>Resume an assisted_sales project in the seller wizard.</p>
            </div>
            {loadingProjects ? <Loading label="Loading assisted projects" /> : null}
            {!actor ? <Alert tone="info">Save seller access to load assisted projects.</Alert> : null}
            {actor && !loadingProjects && !projects.length ? (
              <div className={styles.matrixEmpty}>No assisted projects yet.</div>
            ) : null}
            <div className={styles.salesProjectList}>
              {projects.map((project) => (
                <button
                  className={styles.salesProjectItem}
                  key={project.project_id}
                  type="button"
                  onClick={() => router.push(`/vendedor-alarmas/plan/${project.project_id}`)}
                >
                  <span>
                    <strong>{project.customer?.full_name ?? "Unnamed customer"}</strong>
                    <small>{project.customer?.email ?? project.project_id}</small>
                  </span>
                  <span>
                    <strong>{project.status}</strong>
                    <small>{project.current_step ?? "no step"}</small>
                  </span>
                </button>
              ))}
            </div>
          </section>
        </div>

        <section className={styles.commandPanel}>
          <form className={styles.form} onSubmit={createProject}>
            <div className={styles.formIntro}>
              <h2>Create assisted project</h2>
              <p className={styles.muted}>Create the customer record and continue directly into the seller wizard.</p>
            </div>
            <div className={styles.formGrid}>
              <Field label="Customer name">
                <TextInput name="full_name" required />
              </Field>
              <Field label="Customer email">
                <TextInput name="email" required type="email" />
              </Field>
              <Field label="Phone">
                <TextInput name="phone" />
              </Field>
              <Field label="Address">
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
              <TextInput name="objective" defaultValue="prevent_intrusion" />
            </Field>
            <div className={styles.actions}>
              <Button disabled={creating || !actor}>{creating ? "Creating..." : "Create and open wizard"}</Button>
            </div>
          </form>
        </section>
      </div>
    </main>
  );
}

function messageFrom(exc: unknown, fallback: string): string {
  return exc instanceof Error ? exc.message : fallback;
}
