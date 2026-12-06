// Typed client for the KFN API.
// Types mirror contracts/*.json (SPEC.md section 5). Change both together.
//
// Mock mode: `VITE_MOCK=true npm run dev` answers every call from contracts/*.json (see mock.ts),
// so the frontend works without Django. mock.ts is loaded only in mock mode, so production
// builds don't include it or the example data.
//
// VITE_API_BASE_URL overrides the API base (default "/api": Vite proxies it in dev, and on
// Databricks Django serves the frontend from the same origin).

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

export interface SlackIdentity {
  id: number;
  user_id: string;
  person_id: number | null;
  real_name: string;
  display_name: string;
}

export interface SlackEncounter {
  id: number;
  ts: string;
  author_id: string;
  mentioned_ids: string[];
  image_count: number;
  unavailable: boolean;
  excluded: boolean;
  decision: "auto" | "separate" | "round";
  linked_round_id: number | null;
  participant_override: number[] | null;
  correction_note: string;
  participants: number[];
  unmatched_ids: string[];
  candidate_round_ids: number[];
  counted_pairs: number[][];
  needs_review: boolean;
}

export type SlackCorrection = Pick<SlackEncounter, "excluded" | "decision" | "linked_round_id" | "participant_override" | "correction_note">;

export interface SlackStatus {
  connection: "disabled" | "test" | "connected" | "offline" | "error";
  enabled: boolean;
  test_mode: boolean;
  channel_id: string | null;
  channel_name: string;
  last_sync: string | null;
  last_contact: string | null;
  syncing: boolean;
  error: string | null;
  imported_posts: number;
  total_records: number;
  review_count: number;
  identities: SlackIdentity[];
  encounters: SlackEncounter[];
  next_offset: number | null;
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
  slackStatus: (offset = 0) => request<SlackStatus>(`/slack/?offset=${offset}`),
  slackSync: () => request<{ queued: boolean }>("/slack/sync/", json("POST", {})),
  mapSlackIdentity: (id: number, person_id: number | null) =>
    request<SlackIdentity>(`/slack/identities/${id}/`, json("PATCH", { person_id })),
  correctSlackEncounter: (id: number, patch: Partial<SlackCorrection>) =>
    request<{ updated: boolean }>(`/slack/encounters/${id}/`, json("PATCH", patch)),
};

export type Api = typeof live;

// Each call loads mock.ts on first use. When VITE_MOCK is unset at build time, MOCK is the
// constant false and the bundler drops this branch and the mock module.
function lazyMock(): Api {
  const load = () => import("./mock").then((m) => m.mock);
  return {
    listPeople: () => load().then((m) => m.listPeople()),
    addPerson: (name) => load().then((m) => m.addPerson(name)),
    updatePerson: (id, patch) => load().then((m) => m.updatePerson(id, patch)),
    preview: (presentIds, k, seed) => load().then((m) => m.preview(presentIds, k, seed)),
    confirm: (k, groups) => load().then((m) => m.confirm(k, groups)),
    listRounds: () => load().then((m) => m.listRounds()),
    graph: () => load().then((m) => m.graph()),
    slackStatus: (offset) => load().then((m) => m.slackStatus(offset)),
    slackSync: () => load().then((m) => m.slackSync()),
    mapSlackIdentity: (id, personId) => load().then((m) => m.mapSlackIdentity(id, personId)),
    correctSlackEncounter: (id, patch) => load().then((m) => m.correctSlackEncounter(id, patch)),
  };
}

export const api: Api = MOCK ? lazyMock() : live;
