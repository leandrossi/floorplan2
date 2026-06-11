import { act, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CheckoutReturnPage } from "./CheckoutReturnPage";

const checkoutApi = vi.hoisted(() => ({
  getCheckoutStatus: vi.fn(),
}));

vi.mock("@/lib/api", () => ({ api: checkoutApi }));
vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: ReactNode }) => <a href={href}>{children}</a>,
}));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams("checkout_session_id=checkout-1"),
}));

describe("CheckoutReturnPage", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("polls checkout status until an order is available", async () => {
    checkoutApi.getCheckoutStatus
      .mockResolvedValueOnce({
        checkout_session_id: "checkout-1",
        project_id: "project-1",
        kit_price_snapshot_id: "snapshot-1",
        status: "created",
        amount_cents: 12000,
        currency: "EUR",
        provider: "manual",
        order_id: null,
        failure_reason: null,
      })
      .mockResolvedValueOnce({
        checkout_session_id: "checkout-1",
        project_id: "project-1",
        kit_price_snapshot_id: "snapshot-1",
        status: "paid",
        amount_cents: 12000,
        currency: "EUR",
        provider: "manual",
        order_id: "order-1",
        failure_reason: null,
      });

    render(<CheckoutReturnPage />);

    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByText(/Checkout status: created/)).toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1500);
      await Promise.resolve();
    });

    expect(checkoutApi.getCheckoutStatus).toHaveBeenCalledTimes(2);
    expect(screen.getByText(/Payment confirmed/)).toBeInTheDocument();
  });
});
