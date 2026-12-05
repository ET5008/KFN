// Typed client for the KFN API. Owner: lane D.
// Types mirror contracts/*.json (SPEC.md section 5). Change them only with lane C.
//
// Mock mode: `VITE_MOCK=true npm run dev` answers every call from contracts/*.json, so the
// frontend works without Django. Mutations in mock mode return the example and save nothing.
//
// VITE_API_BASE_URL overrides the API base (default "/api": Vite proxies it in dev, and on
// Databricks Django serves the frontend from the same origin).
import mockPeople from "../../contracts/people.json";
import mockRound from "../../contracts/round.json";
import mockRounds from "../../contracts/rounds.json";
import mockGraph from "../../contracts/graph.json";

const BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(/\/$/, "");
const MOCK = import.meta.env.VITE_MOCK === "true";

export interface Person {
  id: number;
  name: string;
  active: boolean;
  created_at: string;
}

export interface PersonRef {
  id: number;
  name: string;
}

export interface PreviewGroup {
  members: PersonRef[];
  cost: number; // sum of w² inside the group
  max_w: number; // most times any two members have already shared a group
}

export interface Preview {
  k: number;
  groups: PreviewGroup[];
  total_cost: number;
}

export interface RoundRecord {
  id: number;
  created_at: string;
  k: number;
  groups: PersonRef[][];
}

export interface GraphNode {
  id: number;
  name: string;
  active: boolean;
}

export interface GraphEdge {
  a: number;
  b: number;
  w: number; // rounds in which a and b shared a group
}

export interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
  latest_round_groups: number[][];
  latest_round_id: number | null;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function flattenErrors(body: unknown): string {
  if (typeof body === "string") return body;
  if (Array.isArray(body)) return body.map(flattenErrors).join(" ");
  if (body && typeof body === "object") {
    return Object.values(body as Record<string, unknown>).map(flattenErrors).join(" ");
  }
  return String(body);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", Accept: "application/json", ...init?.headers },
  });
  const text = await res.text();
  const body = text ? JSON.parse(text) : null;
  if (!res.ok) throw new ApiError(res.status, flattenErrors(body) || res.statusText);
  return body as T;
}

const json = (method: string, data: unknown): RequestInit => ({ method, body: JSON.stringify(data) });

const live = {
  listPeople: () => request<Person[]>("/people/"),
  addPerson: (name: string) => request<Person>("/people/", json("POST", { name })),
  updatePerson: (id: number, patch: Partial<Pick<Person, "name" | "active">>) =>
    request<Person>(`/people/${id}/`, json("PATCH", patch)),
  preview: (present_ids: number[], k: number, seed?: number) =>
    request<Preview>("/rounds/preview/", json("POST", { present_ids, k, seed })),
  confirm: (k: number, groups: number[][]) =>
    request<RoundRecord>("/rounds/confirm/", json("POST", { k, groups })),
  listRounds: () => request<RoundRecord[]>("/rounds/"),
  graph: () => request<GraphData>("/graph/"),
};

const resolve = <T,>(value: unknown) => Promise.resolve(structuredClone(value) as T);
let mockRoundsState: RoundRecord[] = structuredClone(mockRounds);

function mockGroups(presentIds: number[], k: number): PersonRef[][] {
  const present = mockPeople.filter((person) => presentIds.includes(person.id));
  if (present.length === 0) return [];

  const q = Math.floor(present.length / k);
  const r = present.length % k;
  const sizes =
    present.length <= k
      ? [present.length]
      : r === 0
        ? Array<number>(q).fill(k)
        : r === 1
          ? [...Array<number>(q - 1).fill(k), k + 1]
          : [...Array<number>(q).fill(k), r];

  let offset = 0;
  return sizes.map((size) => {
    const group = present.slice(offset, offset + size).map(({ id, name }) => ({ id, name }));
    offset += size;
    return group;
  });
}

const mock: typeof live = {
  listPeople: () => resolve<Person[]>(mockPeople),
  addPerson: (name) =>
    resolve<Person>({ id: Date.now(), name, active: true, created_at: new Date().toISOString() }),
  updatePerson: (id, patch) =>
    resolve<Person>({ ...(mockPeople.find((p) => p.id === id) ?? mockPeople[0]), ...patch }),
  preview: (presentIds, k) => {
    const groups = mockGroups(presentIds, k);
    return resolve<Preview>({
      k,
      groups: groups.map((members) => ({ members, cost: 0, max_w: 0 })),
      total_cost: 0,
    });
  },
  confirm: (k, groups) => {
    const peopleById = new Map(mockPeople.map(({ id, name }) => [id, name]));
    const saved: RoundRecord = {
      ...mockRound,
      id: Math.max(0, ...mockRoundsState.map((round) => round.id)) + 1,
      k,
      created_at: new Date().toISOString(),
      groups: groups.map((group) =>
        group.map((id) => ({ id, name: peopleById.get(id) ?? `person ${id}` })),
      ),
    };
    mockRoundsState = [saved, ...mockRoundsState];
    return resolve<RoundRecord>(saved);
  },
  listRounds: () => resolve<RoundRecord[]>(mockRoundsState),
  graph: () => resolve<GraphData>(mockGraph),
};

export const api = MOCK ? mock : live;
