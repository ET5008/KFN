import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import SlackPage from "../pages/Slack";
import Visualizer from "../pages/Visualizer";
import { graph, people, rounds } from "./fixtures";
import statusFixture from "../../../contracts/slack_status.json";

vi.mock("cytoscape", () => ({ default: () => ({ on: vi.fn(), destroy: vi.fn() }) }));

const status = {
  ...statusFixture, connection: "connected", enabled: true, channel_id: "CPICTURES", imported_posts: 1,
  identities: [{ id: 1, user_id: "UAAA", person_id: null }],
  encounters: [{ id: 1, ts: "1700000000.000001", author_id: "UAAA", mentioned_ids: ["UBBB"], image_count: 2,
    unavailable: false, excluded: false, decision: "auto", linked_round_id: null, participant_override: null,
    correction_note: "", participants: [1, 2], unmatched_ids: ["UAAA"], candidate_round_ids: [1], counted_pairs: [], needs_review: true }],
};

function stub() {
  const fetcher = vi.fn(async (input: RequestInfo | URL) => {
    const url = input.toString();
    const data = url.includes("/slack/?") ? status : url.endsWith("/people/") ? people : url.endsWith("/rounds/") ? rounds : { updated: true, queued: true };
    return new Response(JSON.stringify(data), { status: 200 });
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

describe("Slack integration", () => {
  it("shows cached Slack real names for authors, mentions and identity mapping", async () => {
    const named = { ...status, identities: [
      { id: 1, user_id: "UAAA", person_id: null, real_name: "Ada Example", display_name: "Ada" },
      { id: 2, user_id: "UBBB", person_id: null, real_name: "", display_name: "Ben Example" },
    ] };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => new Response(JSON.stringify(
      input.toString().includes("/slack/?") ? named : input.toString().endsWith("/people/") ? people : rounds,
    ))));
    render(<SlackPage />);
    expect(await screen.findByRole("combobox", { name: "KFN participant for Ada Example" })).toBeInTheDocument();
    expect(screen.getByText(/Author Ada Example · mentions Ben Example/)).toBeInTheDocument();
    expect(screen.queryByText(/Author UAAA/)).not.toBeInTheDocument();
  });
  it("shows read-only status, unmatched identities, and queues manual synchronization", async () => {
    const fetcher = stub(); render(<SlackPage />);
    expect(await screen.findByText("#pictures · CPICTURES")).toBeInTheDocument();
    expect(screen.getByText(/1 unmatched/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Sync now" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Synchronization queued");
    const call = fetcher.mock.calls.find(([url]) => url.toString().endsWith("/slack/sync/"));
    expect(call).toBeTruthy();
  });

  it("maps stable IDs and saves explicit round decisions and exclusions", async () => {
    const fetcher = stub(); render(<SlackPage />);
    const mapping = await screen.findByRole("combobox", { name: "KFN participant for UAAA" });
    fireEvent.change(mapping, { target: { value: "1" } });
    await screen.findByText("Identity mapping saved.");
    fireEvent.click(screen.getByText("Review or correct encounter"));
    fireEvent.change(screen.getByRole("combobox", { name: "How should this post count?" }), { target: { value: "round" } });
    fireEvent.change(screen.getByRole("combobox", { name: "KFN round" }), { target: { value: "1" } });
    fireEvent.click(screen.getByRole("checkbox", { name: "Exclude this encounter" }));
    fireEvent.click(screen.getByRole("button", { name: "Save correction" }));
    await screen.findByText("Encounter corrected.");
    expect(fetcher.mock.calls.some(([url]) => url.toString().endsWith("/slack/identities/1/"))).toBe(true);
    expect(fetcher.mock.calls.some(([url]) => url.toString().endsWith("/slack/encounters/1/"))).toBe(true);
  });

  it("refreshes both graph data and heatmap when server encounters change", async () => {
    vi.useFakeTimers();
    let current = graph;
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(current))));
    const view = render(<MemoryRouter><Visualizer /></MemoryRouter>);
    try {
      await act(async () => { await vi.advanceTimersByTimeAsync(1); });
      fireEvent.click(screen.getByRole("tab", { name: "Heatmap" }));
      expect(screen.getByTestId("cell-1-2")).toHaveTextContent("met 1×");
      current = { ...graph, edges: graph.edges.map((edge) => edge.a === 1 && edge.b === 2 ? { ...edge, w: 3 } : edge) };
      await act(async () => { await vi.advanceTimersByTimeAsync(15000); });
      expect(screen.getByTestId("cell-1-2")).toHaveTextContent("met 3×");
      view.unmount();
      expect(vi.getTimerCount()).toBe(0);
    } finally { vi.useRealTimers(); }
  });
});
