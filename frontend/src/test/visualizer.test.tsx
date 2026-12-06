import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { heatColor } from "../pages/Visualizer";
import { graph, stubApi } from "./fixtures";

// jsdom has no canvas, so the cytoscape renderer is replaced; we capture what it is given.
const cyCalls: {
  elements: { data: Record<string, unknown>; classes?: string }[];
}[] = [];
vi.mock("cytoscape", () => ({
  default: (opts: (typeof cyCalls)[number]) => {
    cyCalls.push(opts);
    return { on: vi.fn(), destroy: vi.fn() };
  },
}));

function renderVisualizer() {
  return render(
    <MemoryRouter initialEntries={["/visualize"]}>
      <App />
    </MemoryRouter>,
  );
}

describe("Visualizer page", () => {
  it("renders the graph tab with w>0 edges and the latest round highlighted", async () => {
    stubApi({ "/graph/": graph });
    renderVisualizer();
    expect(await screen.findByTestId("graph")).toBeInTheDocument();
    await waitFor(() => expect(cyCalls.length).toBeGreaterThan(0));
    const edges = cyCalls.at(-1)!.elements.filter((e) => "source" in e.data);
    expect(edges).toHaveLength(graph.edges.length);
    const eliFay = edges.find((e) => e.data.w === 2)!;
    expect(eliFay.classes).toBe("meeting latest"); // Eli and Fay shared a group in the latest round
    expect(eliFay.data.width).toBe(5);
    const anaBen = edges.find(
      (e) => e.data.source === "1" && e.data.target === "2",
    )!;
    expect(anaBen.data.width).toBe(2.5);
    expect(anaBen.classes).toBe("meeting"); // only round 1
  });

  it("renders the heatmap tab with counts on hover", async () => {
    stubApi({ "/graph/": graph });
    renderVisualizer();
    fireEvent.click(await screen.findByRole("tab", { name: "Heatmap" }));
    const cell = screen.getByTestId("cell-5-6");
    expect(cell).toHaveTextContent("Eli – Fay: met 2× (latest round)");
    expect(cell.getAttribute("stroke")).not.toBeNull();
    expect(screen.getByTestId("cell-1-3")).toHaveTextContent("met 0×");
    fireEvent.mouseEnter(screen.getByTestId("cell-1-2"));
    expect(screen.getByRole("tooltip")).toHaveTextContent("Ana – Ben: met 1×");
    expect(screen.queryByTestId("cell-1-1")).toBeNull();
  });

  it("heatColor maps 0 to neutral and max to the darkest matcha step", () => {
    expect(heatColor(0, 3)).toBe("#f2f1e7");
    expect(heatColor(3, 3)).toBe("#285837");
    expect(heatColor(1, 3)).toBe("#e6edcf");
    expect(heatColor(1, 3)).not.toBe(heatColor(3, 3));
  });

  it("renders an empty graph state", async () => {
    stubApi({
      "/graph/": {
        nodes: [],
        edges: [],
        latest_round_groups: [],
        latest_round_id: null,
      },
    });
    renderVisualizer();
    expect(
      await screen.findByText("No people yet. Add people on the Roster page."),
    ).toBeInTheDocument();
  });

  it("renders no-round and API error states", async () => {
    stubApi({
      "/graph/": {
        nodes: graph.nodes,
        edges: [],
        latest_round_groups: [],
        latest_round_id: null,
      },
    });
    renderVisualizer();
    expect(
      await screen.findByText(
        "No confirmed rounds yet. Confirm a round to build interaction history.",
      ),
    ).toBeInTheDocument();
  });

  it("renders an API error", async () => {
    stubApi({});
    renderVisualizer();
    expect(await screen.findByRole("alert")).toHaveTextContent("not found");
  });
});
