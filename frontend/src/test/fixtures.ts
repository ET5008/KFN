// Test fixtures come straight from contracts/, so tests break if the contract changes.
import { vi } from "vitest";
import type { GraphData, Person, Preview, RoundRecord } from "../api";
import peopleJson from "../../../contracts/people.json";
import previewJson from "../../../contracts/preview_response.json";
import mockRoundJson from "../../../contracts/round.json";
import roundsJson from "../../../contracts/rounds.json";
import graphJson from "../../../contracts/graph.json";

export const people: Person[] = peopleJson;
export const preview: Preview = previewJson;
export const round: RoundRecord = mockRoundJson;
export const rounds: RoundRecord[] = roundsJson;
export const graph: GraphData = graphJson;

/** Stubs global fetch, routing by URL path to fixture JSON. */
export function stubApi(routes: Record<string, unknown>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const key = Object.keys(routes).find((k) => url.endsWith(k));
    if (!key) return new Response(JSON.stringify({ detail: "not found" }), { status: 404 });
    return new Response(JSON.stringify(routes[key]), { status: 200 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
