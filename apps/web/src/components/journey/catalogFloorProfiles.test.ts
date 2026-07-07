import { describe, expect, it } from "vitest";

import {
  catalogFieldsForFloor,
  defaultCatalogProfile,
  defaultCatalogProfiles,
  normalizeCatalogProfile,
} from "./catalogFloorProfiles";

describe("catalogFloorProfiles", () => {
  it("uses all room types on the ground floor", () => {
    expect(catalogFieldsForFloor(0)).toHaveLength(8);
    expect(defaultCatalogProfile(0)).toMatchObject({
      cocina: 1,
      living_comedor: 1,
    });
  });

  it("limits upper floors to bedroom, bathroom, and office", () => {
    expect(catalogFieldsForFloor(1).map((field) => field.key)).toEqual([
      "dormitorios",
      "banos",
      "oficina_escritorio",
    ]);
    expect(defaultCatalogProfile(1)).toMatchObject({
      dormitorios: 2,
      banos: 1,
      cocina: 0,
      living_comedor: 0,
    });
  });

  it("zeros hidden upper-floor keys in the payload", () => {
    const normalized = normalizeCatalogProfile(1, {
      dormitorios: 3,
      banos: 2,
      cocina: 1,
      living_comedor: 1,
      lavadero: 1,
      cochera: 1,
      oficina_escritorio: 1,
      otros: 2,
    });
    expect(normalized).toEqual({
      dormitorios: 3,
      banos: 2,
      oficina_escritorio: 1,
      cocina: 0,
      living_comedor: 0,
      lavadero: 0,
      cochera: 0,
      otros: 0,
    });
  });

  it("builds per-floor defaults for multi-floor projects", () => {
    expect(defaultCatalogProfiles(2)[1]).toEqual(defaultCatalogProfile(1));
  });
});
