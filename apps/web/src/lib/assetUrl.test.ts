import { describe, expect, it } from "vitest";
import { assetUrl } from "./assetUrl";

describe("assetUrl", () => {
  it("resolves api-relative paths against the api origin", () => {
    expect(assetUrl("/api/catalog/floorplan-templates/res-2bed-1bath-001/preview")).toBe(
      "http://localhost:8000/api/catalog/floorplan-templates/res-2bed-1bath-001/preview",
    );
  });

  it("returns absolute urls unchanged", () => {
    expect(assetUrl("https://cdn.example.com/plan.png")).toBe("https://cdn.example.com/plan.png");
  });
});
