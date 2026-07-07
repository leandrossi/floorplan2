import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";
import type { ProjectFloor, TemplateCandidate } from "@/lib/types";
import {
  FloorReviewSwitcher,
  FloorSetupChecklist,
  floorBatchErrorMessage,
  getFloorStatusLabel,
  TemplateFloorplanSelector,
} from "./FloorSetupComponents";
import styles from "./Journey.module.css";

const singleFloor: ProjectFloor[] = [
  {
    floor_id: "floor-0",
    floor_index: 0,
    label: "Planta baja",
    source_type: "template",
    status: "ready_for_review",
    is_main_floor: true,
    template_id: "res-2bed-1bath-001",
    active_upload: null,
    latest_planner_run: null,
    review_id: null,
  },
];

const twoFloors: ProjectFloor[] = [
  {
    floor_id: "floor-0",
    floor_index: 0,
    label: "Planta baja",
    source_type: "template",
    status: "source_configured",
    is_main_floor: true,
    template_id: "res-2bed-1bath-001",
    active_upload: null,
    latest_planner_run: null,
    review_id: null,
  },
  {
    floor_id: "floor-1",
    floor_index: 1,
    label: "Planta 1",
    source_type: "template",
    status: "pending_source",
    is_main_floor: false,
    template_id: null,
    active_upload: null,
    latest_planner_run: null,
    review_id: null,
  },
];

const exactCandidate = (overrides: Partial<TemplateCandidate> = {}): TemplateCandidate => ({
  template_id: "res-2bed-1bath-001",
  label: "2 dormitorios, 1 bano",
  environment_counts: {},
  match_quality: "exact",
  match_explanation: "Coincidencia exacta con los ambientes solicitados.",
  rank: 1,
  preview_url: "/api/catalog/floorplan-templates/res-2bed-1bath-001/preview",
  ...overrides,
});

describe("FloorReviewSwitcher", () => {
  it("returns null when only one floor is configured", () => {
    const { container } = render(
      <FloorReviewSwitcher floors={singleFloor} activeFloorId="floor-0" onChange={vi.fn()} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("renders tablist semantics and marks the active floor", () => {
    const onChange = vi.fn();
    render(<FloorReviewSwitcher floors={twoFloors} activeFloorId="floor-0" onChange={onChange} />);

    expect(screen.getByRole("tablist", { name: "Floors" })).toBeInTheDocument();
    const tabs = screen.getAllByRole("tab");
    expect(tabs).toHaveLength(2);
    expect(tabs[0]).toHaveAttribute("aria-selected", "true");
    expect(tabs[1]).toHaveAttribute("aria-selected", "false");

    fireEvent.click(tabs[1]);
    expect(onChange).toHaveBeenCalledWith("floor-1");
  });
});

describe("getFloorStatusLabel", () => {
  it("maps pending upload floors to human-readable labels", () => {
    expect(getFloorStatusLabel(twoFloors[1], "upload")).toBe("Needs file upload");
    expect(getFloorStatusLabel(twoFloors[0], "upload")).toBe("File saved");
  });
});

describe("FloorSetupChecklist", () => {
  it("shows configured count for multi-floor projects", () => {
    render(<FloorSetupChecklist floors={twoFloors} />);
    expect(screen.getByRole("status")).toHaveTextContent("1 of 2 floors configured");
  });

  it("shows processing copy during batch", () => {
    render(<FloorSetupChecklist floors={twoFloors} processing />);
    expect(screen.getByRole("status")).toHaveTextContent("Analyzing your floorplans…");
  });

  it("shows analyzed progress after partial batch success", () => {
    render(
      <FloorSetupChecklist
        floors={[
          { ...twoFloors[0], status: "ready_for_review" },
          { ...twoFloors[1], status: "source_configured" },
        ]}
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent("1 of 2 floors analyzed");
  });
});

describe("floorBatchErrorMessage", () => {
  it("appends blocking floor labels to API messages", () => {
    const message = floorBatchErrorMessage(
      new ApiError("Conflict", 409, {
        detail: {
          message: "Processing failed for Planta 1.",
          blocking_floor_ids: ["floor-1"],
        },
      }),
      twoFloors,
      "fallback",
    );
    expect(message).toBe("Processing failed for Planta 1. (Planta 1)");
  });
});

describe("TemplateFloorplanSelector", () => {
  it("shows an empty-state message after a search returns no candidates", () => {
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 2, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[]}
        loading={false}
        searched
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(screen.getByRole("status")).toHaveTextContent("No hay ejemplos creíbles");
  });

  it("renders otros count input", () => {
    const onCountsChange = vi.fn();
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 2, banos: 1, cocina: 1, living_comedor: 1, otros: 0 }}
        candidates={[]}
        loading={false}
        searched={false}
        onCountsChange={onCountsChange}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    const input = screen.getByLabelText("Otros");
    fireEvent.change(input, { target: { value: "1" } });
    expect(onCountsChange).toHaveBeenCalledWith(
      expect.objectContaining({
        otros: 1,
      }),
    );
  });

  it("shows partial-coverage status when API reports partial catalog", () => {
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 1, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[exactCandidate({ template_id: "res-1bed-1bath-001", label: "Variante A", rank: 1 })]}
        coverageStatus="partial"
        loading={false}
        searched
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(screen.getByRole("status")).toHaveTextContent(/ejemplos creíbles/);
  });

  it("shows limited-catalog status when fewer than five results", () => {
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 1, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[
          exactCandidate({ template_id: "res-1bed-1bath-001", label: "Variante A", rank: 1 }),
          exactCandidate({ template_id: "res-1bed-1bath-002", label: "Variante B", rank: 2 }),
        ]}
        loading={false}
        searched
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(screen.getByRole("status")).toHaveTextContent(/Encontramos 2 ejemplos/);
    const status = screen.getByRole("status");
    const firstCard = screen.getAllByRole("article")[0];
    expect(status.compareDocumentPosition(firstCard)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  });

  it("hides limited-catalog status when five results", () => {
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 1, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={Array.from({ length: 5 }, (_, index) =>
          exactCandidate({
            template_id: `res-1bed-${index}`,
            label: `Variante ${index}`,
            rank: index + 1,
            variant_index: index + 1,
          }),
        )}
        loading={false}
        searched
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(screen.queryByText(/Por ahora no hay más opciones/)).not.toBeInTheDocument();
  });

  it("hides result messages before search", () => {
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 2, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[exactCandidate()]}
        loading={false}
        searched={false}
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("renders room legend when rooms_metadata is present", () => {
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 2, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[
          exactCandidate({
            rooms_metadata: {
              "1": { room_type: "living_comedor", label: "Living comedor" },
              "2": { room_type: "dormitorio", label: "Dormitorio" },
            },
          }),
        ]}
        loading={false}
        searched
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(screen.getByLabelText("Leyenda de ambientes")).toBeInTheDocument();
    expect(screen.getByText("Living")).toBeInTheDocument();
    expect(screen.getByText("Dormitorio")).toBeInTheDocument();
  });

  it("renders preview images for template candidates", () => {
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 2, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[exactCandidate()]}
        loading={false}
        searched
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    const image = screen.getByRole("img", { name: "2 dormitorios, 1 bano" });
    expect(image).toHaveAttribute(
      "src",
      "http://localhost:8000/api/catalog/floorplan-templates/res-2bed-1bath-001/preview",
    );
    expect(screen.queryByText("Coincidencia exacta")).not.toBeInTheDocument();
  });

  it("does not render match_explanation", () => {
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 2, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[
          exactCandidate({
            match_explanation: "Difiere en dormitorios 2 vs 1 pedidos.",
          }),
        ]}
        loading={false}
        searched
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(screen.queryByText(/Difiere/)).not.toBeInTheDocument();
  });

  it("uses label only as image alt", () => {
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 2, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[exactCandidate({ label: "Plano visible solo en alt" })]}
        loading={false}
        searched
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(screen.getByRole("img", { name: "Plano visible solo en alt" })).toBeInTheDocument();
    expect(screen.queryByText("Plano visible solo en alt")).not.toBeInTheDocument();
  });

  it("renders placeholder when preview missing", () => {
    const { container } = render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 2, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[exactCandidate({ preview_url: null })]}
        loading={false}
        searched
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(container.querySelector(`.${styles.templatePreviewPlaceholder}`)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Usar este ejemplo" })).toBeEnabled();
  });

  it("keeps selection enabled with limited catalog", () => {
    const onSelect = vi.fn();
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 1, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[
          exactCandidate({ template_id: "res-1bed-1bath-001", rank: 1 }),
          exactCandidate({ template_id: "res-1bed-1bath-002", rank: 2 }),
        ]}
        loading={false}
        searched
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={onSelect}
      />,
    );

    const buttons = screen.getAllByRole("button", { name: "Usar este ejemplo" });
    expect(buttons).toHaveLength(2);
    fireEvent.click(buttons[0]);
    expect(onSelect).toHaveBeenCalledWith("res-1bed-1bath-001");
  });

  it("shows loading state on search button", () => {
    render(
      <TemplateFloorplanSelector
        counts={{ dormitorios: 2, banos: 1, cocina: 1, living_comedor: 1 }}
        candidates={[]}
        loading
        searched={false}
        onCountsChange={vi.fn()}
        onSearch={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Buscando..." })).toBeDisabled();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
});
