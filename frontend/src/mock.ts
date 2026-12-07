// Mock API for `VITE_MOCK=true npm run dev`: answers from contracts/*.json and keeps confirmed
// rounds in memory. Loaded only in mock mode (see api.ts).
import mockPeople from "../../contracts/people.json";
import mockRound from "../../contracts/round.json";
import mockRounds from "../../contracts/rounds.json";
import mockGraph from "../../contracts/graph.json";
import slackStatus from "../../contracts/slack_status.json";
import type { Api, GraphData, Person, PersonRef, Preview, RoundRecord } from "./api";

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

export const mock: Api = {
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
  slackStatus: () => resolve(slackStatus),
  slackSync: () => resolve({ queued: true }),
  mapSlackIdentity: (id, person_id) => resolve({ id, user_id: "UDEMO", person_id, real_name: "", display_name: "" }),
  correctSlackEncounter: () => resolve({ updated: true }),
};
