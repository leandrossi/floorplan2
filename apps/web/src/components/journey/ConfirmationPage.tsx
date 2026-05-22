"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { formatCents } from "@/lib/money";
import type { Order, UUID } from "@/lib/types";
import { Alert, Card, Loading } from "@/components/ui";
import styles from "./Journey.module.css";

export function ConfirmationPage({ orderId }: { orderId: UUID }) {
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getOrder(orderId)
      .then(setOrder)
      .catch((exc) => setError(exc instanceof Error ? exc.message : "Could not load order."));
  }, [orderId]);

  return (
    <main className="page-shell">
      <div className={styles.confirmation}>
        <Card>
          <div className={styles.eyebrow}>Order confirmation</div>
          {!order && !error ? <Loading label="Loading order" /> : null}
          {error ? <Alert tone="danger">{error}</Alert> : null}
          {order ? (
            <>
              <h1>{order.order_number}</h1>
              <p className={styles.muted}>
                Payment status: {order.payment_status}. Confirmation email: {order.email_status}.
              </p>
              <div className={styles.total}>
                <span>Total paid</span>
                <span>{formatCents(order.total_cents, order.currency)}</span>
              </div>
            </>
          ) : null}
        </Card>

        {order ? (
          <Card>
            <h2>Your kit</h2>
            <div className={styles.priceGrid}>
              {order.line_items.map((item) => (
                <div className={styles.priceRow} key={item.sku}>
                  <span>
                    {item.name} x {item.quantity}
                  </span>
                  <strong>{formatCents(item.subtotal_cents, order.currency)}</strong>
                </div>
              ))}
            </div>
            <h2>Next steps</h2>
            <p className={styles.muted}>
              Our team will contact you at {order.customer.email ?? "your provided email"} to coordinate
              installation and any remaining service details.
            </p>
          </Card>
        ) : null}
      </div>
    </main>
  );
}
