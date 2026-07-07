import type { GeneratedFloorplanFormValues } from "@/lib/types";

export type CatalogCountField = {
  key: keyof GeneratedFloorplanFormValues;
  label: string;
  max: number;
};

const GROUND_FLOOR_FIELDS: CatalogCountField[] = [
  { key: "dormitorios", label: "Bedrooms", max: 4 },
  { key: "banos", label: "Bathrooms", max: 3 },
  { key: "cocina", label: "Kitchen", max: 1 },
  { key: "living_comedor", label: "Living/dining", max: 1 },
  { key: "lavadero", label: "Laundry", max: 1 },
  { key: "cochera", label: "Garage", max: 1 },
  { key: "oficina_escritorio", label: "Office", max: 1 },
  { key: "otros", label: "Other", max: 3 },
];

const UPPER_FLOOR_FIELDS: CatalogCountField[] = [
  { key: "dormitorios", label: "Bedrooms", max: 4 },
  { key: "banos", label: "Bathrooms", max: 3 },
  { key: "oficina_escritorio", label: "Office", max: 1 },
];

const GROUND_FLOOR_DEFAULT: GeneratedFloorplanFormValues = {
  dormitorios: 2,
  banos: 1,
  cocina: 1,
  living_comedor: 1,
  lavadero: 0,
  cochera: 0,
  oficina_escritorio: 0,
  otros: 0,
};

const UPPER_FLOOR_DEFAULT: GeneratedFloorplanFormValues = {
  dormitorios: 2,
  banos: 1,
  cocina: 0,
  living_comedor: 0,
  lavadero: 0,
  cochera: 0,
  oficina_escritorio: 0,
  otros: 0,
};

export function catalogFieldsForFloor(floorIndex: number): CatalogCountField[] {
  return floorIndex === 0 ? GROUND_FLOOR_FIELDS : UPPER_FLOOR_FIELDS;
}

export function defaultCatalogProfile(floorIndex: number): GeneratedFloorplanFormValues {
  return floorIndex === 0 ? { ...GROUND_FLOOR_DEFAULT } : { ...UPPER_FLOOR_DEFAULT };
}

export function defaultCatalogProfiles(count: number): GeneratedFloorplanFormValues[] {
  return Array.from({ length: count }, (_, index) => defaultCatalogProfile(index));
}

export function normalizeCatalogProfile(
  floorIndex: number,
  values: GeneratedFloorplanFormValues,
): GeneratedFloorplanFormValues {
  if (floorIndex === 0) {
    return { ...values };
  }
  return {
    dormitorios: values.dormitorios,
    banos: values.banos,
    oficina_escritorio: values.oficina_escritorio,
    cocina: 0,
    living_comedor: 0,
    lavadero: 0,
    cochera: 0,
    otros: 0,
  };
}
