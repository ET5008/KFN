import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { graph, stubApi } from "./fixtures";

vi.mock("cytoscape", () => ({
  default: () => ({ on: vi.fn(), destroy: vi.fn() }),
}));

describe("Keyboard access to connections", () => {
  it("supports arrow-key tabs and focused heatmap tooltips", async () => {
    stubApi({ "/graph/": graph });
    render(
      <MemoryRouter initialEntries={["/visualize"]}>
        <App />
      </MemoryRouter>,
    );
    const graphTab = await screen.findByRole("tab", { name: "Graph" });
    fireEvent.keyDown(graphTab, { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: "Heatmap" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Heatmap" })).toHaveFocus();
    const cell = await screen.findByTestId("cell-1-2");
    fireEvent.focus(cell);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Ana – Ben: met 1×");
    fireEvent.blur(cell);
    expect(screen.queryByRole("tooltip")).not.toBeInTheDocument();
    fireEvent.keyDown(screen.getByRole("tab", { name: "Heatmap" }), {
      key: "Home",
    });
    expect(graphTab).toHaveAttribute("aria-selected", "true");
    expect(graphTab).toHaveFocus();
  });

  it("offers a readable description of the canvas network", async () => {
    stubApi({ "/graph/": graph });
    render(
      <MemoryRouter initialEntries={["/visualize"]}>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByTestId("graph")).toHaveAttribute("role", "img");
    fireEvent.click(screen.getByText("Read connection details"));
    expect(screen.getByText("Ana – Ben: met 1×")).toBeVisible();
  });
});
