"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { CheckoutStatus } from "@/lib/types";
import { Alert, Button, Card, Loading } from "@/components/ui";
import styles from "./Journey.module.css";

export function CheckoutReturnPage() {
  const params = useSearchParams();
  const checkoutSessionId = params.get("checkout_session_id");
  const [status, setStatus] = useState<CheckoutStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!checkoutSessionId) return;

    const sessionId = checkoutSessionId;
    let cancelled = false;
    let timer: number | null = null;
    const terminalStatuses = new Set(["paid", "failed", "cancelled", "expired"]);

    async function poll(attempt = 0) {
      try {
        const nextStatus = await api.getCheckoutStatus(sessionId);
        if (cancelled) return;
        setStatus(nextStatus);
        setError(null);
        if (nextStatus.order_id || terminalStatuses.has(nextStatus.status) || attempt >= 8) return;
        timer = window.setTimeout(() => void poll(attempt + 1), Math.min(1500 + attempt * 1000, 5000));
      } catch (exc) {
        if (!cancelled) setError(exc instanceof Error ? exc.message : "Could not check checkout status.");
      }
    }

    void poll();
    return () => {
      cancelled = true;
      if (timer !== null) window.clearTimeout(timer);
    };
  }, [checkoutSessionId]);

  if (!checkoutSessionId) {
    return (
      <main className="page-shell">
        <Card>
          <Alert tone="danger">Missing checkout session. Return to your plan and retry checkout.</Alert>
        </Card>
      </main>
    );
  }

  return (
    <main className="page-shell">
      <Card className={styles.confirmation}>
        <div>
          <div className={styles.eyebrow}>Checkout return</div>
          <h1>Confirming your demo checkout</h1>
          <p className={styles.muted}>
            We are checking the checkout status. In demo mode this can stay pending because no real card payment is
            processed.
          </p>
        </div>
        {error ? <Alert tone="danger">{error}</Alert> : null}
        {!status ? <Loading label="Checking checkout" /> : null}
        {status ? (
          status.order_id ? (
            <Alert tone="success">
              Payment confirmed. <Link href={`/confirmation/${status.order_id}`}>Open confirmation</Link>
            </Alert>
          ) : (
            <Alert tone={status.status === "failed" ? "danger" : "info"}>
              Checkout status: {status.status}. {status.failure_reason ?? "Demo checkout is waiting for approval."}
            </Alert>
          )
        ) : null}
        <div className={styles.actions}>
          <Button variant="quiet" onClick={() => window.location.reload()}>
            Check again
          </Button>
        </div>
      </Card>
    </main>
  );
}
