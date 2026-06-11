export const SALES_ACTOR_STORAGE_KEY = "floorplan_sales_actor";

export type SalesActor = {
  role: "sales";
  email: string;
};

export function getSalesActor(): SalesActor | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(SALES_ACTOR_STORAGE_KEY);
  if (!raw) return null;

  try {
    const parsed = JSON.parse(raw) as Partial<SalesActor>;
    if (parsed.role !== "sales" || !parsed.email?.trim()) return null;
    return { role: "sales", email: parsed.email.trim() };
  } catch {
    return null;
  }
}

export function setSalesActor(actor: SalesActor): void {
  window.localStorage.setItem(
    SALES_ACTOR_STORAGE_KEY,
    JSON.stringify({ role: "sales", email: actor.email.trim() }),
  );
}

export function clearSalesActor(): void {
  window.localStorage.removeItem(SALES_ACTOR_STORAGE_KEY);
}
