import { describe, expect, it } from "vitest";
import { formatCents } from "./money";

describe("formatCents", () => {
  it("formats backend integer cents without changing the value", () => {
    expect(formatCents(34600, "EUR")).toContain("346");
  });
});
