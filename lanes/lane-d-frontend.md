# Lane D brief: frontend (and demo)

**You own:** `frontend/`.
**Goal:** a clean demo-ready UI for the MVP flow: roster, choose k, preview / regenerate / confirm
groups, history, graph and heatmap. It must work against mocks now and the real API later
with no code change.

## Context

- React 19 + Vite + TypeScript, from pair-y v1. Pages: `Roster` (attendance + `RoundPanel`),
  `History`, `Visualizer` (Cytoscape graph + SVG heatmap).
- `src/api.ts` holds the types (mirroring `contracts/*.json`) and a mock mode:
  `VITE_MOCK=true npm run dev` answers every call from `contracts/`. PowerShell:
  `$env:VITE_MOCK="true"; npm run dev`.
- Tests (`src/test/`) load their fixtures from `contracts/`, so a contract change breaks them on purpose.
- The k selector, group preview, history for groups, and graph/heatmap for groups already work.

## Tasks, in order

1. `npm install`, `npx tsc`, `npx vitest run`: everything should pass. Then run mock mode and click
   through every page.
2. **Round panel polish:** show each group as a card with member names; a badge per group
   ("all new" or "some met N×"); a one-line summary of sizes ("4 groups: 3, 3, 3, 4"); disable
   Generate when fewer than 2 people are present or k > present count; keep Regenerate and Confirm.
3. **Header and copy:** KFN name and the one-line pitch ("KNN finds the people most like you. KFN
   finds the ones you haven't met.") on the roster page.
4. **Graph:** highlight edges from the latest round (already wired via `latest_round_groups`);
   add a small legend line "N people · M pairs have met · latest round #X" (exists; keep it accurate).
5. **Empty and error states** on every page (no people, no rounds, API error).
6. Tests for anything you add, in `src/test/`, using `stubApi` and the contract fixtures.
7. **Demo:** write `frontend/DEMO.md` with the 2-minute click-path from `SPEC.md` section 8, and
   record a backup screen capture once the real backend works.

## Done when

- `npx tsc` and `npx vitest run` pass.
- Mock mode and real mode (`npm run dev` with Django on :8000) both run the full flow.
- `npm run build` succeeds (lane B serves `frontend/dist`).

## Don't

- Don't change the types in `api.ts` or the JSON in `contracts/` on your own: those are shared
  with lane C. Ask for the change in your status note.
- Don't add a UI library or CSS framework. Plain CSS in `src/styles.css`.
- Keep the Visualizer lazy-loaded (Cytoscape is large).
