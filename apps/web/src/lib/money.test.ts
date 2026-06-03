import { describe, expect, it } from "vitest";
import { formatCents } from "./money";

describe("formatCents", () => {
  it("formats backend integer cents without changing the value", () => {
    expect(formatCents(34600, "EUR")).toBe("\u20ac346,00");
  });

  it("formats cents with comma decimals and a leading currency symbol", () => {
    expect(formatCents(3000, "USD")).toBe("$30,00");
    expect(formatCents(1200, "EUR")).toBe("\u20ac12,00");
    expect(formatCents(123456, "EUR")).toBe("\u20ac1.234,56");
  });
});
