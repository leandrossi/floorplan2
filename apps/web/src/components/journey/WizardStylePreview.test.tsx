import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { WizardStylePreview } from "./WizardStylePreview";

describe("WizardStylePreview", () => {
  it("renders upload mock by default", () => {
    render(<WizardStylePreview />);
    expect(screen.getByRole("heading", { level: 1, name: /upload the floorplan/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /upload floorplan/i })).toBeInTheDocument();
  });

  it("switches to review and risk mocks", () => {
    render(<WizardStylePreview />);
    fireEvent.click(screen.getByTestId("wizard-nav-plan-validation"));
    expect(screen.getByText(/matrix viewport/i)).toBeInTheDocument();
    expect(screen.getByText(/validation in progress/i)).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("wizard-nav-risk"));
    expect(screen.getByRole("heading", { level: 1, name: /risk diagnosis/i })).toBeInTheDocument();
    expect(screen.getByText(/perimeter exposure/i)).toBeInTheDocument();
  });
});
