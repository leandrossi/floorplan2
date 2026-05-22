import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Stepper } from "./Stepper";

describe("Stepper", () => {
  it("renders shared journey steps", () => {
    render(<Stepper current="price" />);

    expect(screen.getByText("Home basics")).toBeInTheDocument();
    expect(screen.getByText("Final price")).toBeInTheDocument();
    expect(screen.getByText("Confirmation")).toBeInTheDocument();
  });
});
