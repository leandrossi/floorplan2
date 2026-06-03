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
    api
      .getCheckoutStatus(checkoutSessionId)
      .then(setStatus)
      .catch((exc) => setError(exc instanceof Error ? exc.message : "Could not check checkout status."));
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
