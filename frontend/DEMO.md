# KFN Café redesign: 2-minute demo

Visual source: the selected [Café preview frame](https://www.figma.com/design/huo1P9Zbk6mJM3Ze2WEeDo/?node-id=5-4833).
The original people, five tabletops, and status-dot SVGs are bundled in `public/assets/cafe/`.
The three Figma typefaces are self-hosted in `public/fonts/`, with their licenses.

## Start the frontend

From the repository root:

```bash
cd frontend
npm install
VITE_MOCK=true npm run dev
```

Open the Vite URL printed in the terminal (normally `http://localhost:5173`).
Mock mode uses the existing contract fixtures and keeps confirmed rounds in memory until reload.
Roster mutations are not persisted and graph data remains fixture-based. Use the real local API
for the complete persisted-data demo below.

For the live Django API:

```bash
cd frontend
npm run dev
```

This uses `/api` and the Vite proxy in `vite.config.ts`, so Django should be running on port 8000.

## Click path

1. Open the app. The attendance view shares the selected Café concept's paper, ink, and typography.
2. Select participants (or All present), choose `3`, and click Preview groups.
3. Show the illustrated tables: all names and sizes come from the API. Regenerate for another arrangement.
4. Edit attendance returns to the guest list; changing attendance invalidates the old preview.
5. Confirm round, then open History to show the saved groups.
6. Open Connections and switch between Graph and Heatmap. Hover a node/edge/cell for details.
   Arrow keys switch graph/heatmap tabs; focused heatmap cells also show tooltips.
7. Return to Roster, choose `2`, and preview a one-on-one round. Larger custom sizes remain supported.
8. Close: KFN deliberately expands circles, using confirmed meeting history to choose people they have not met.

## Checks

```bash
npx tsc
npx vitest run
npm run build
```

The visualizer remains lazy-loaded. Motion respects `prefers-reduced-motion`; no UI or animation
dependency was added. The backend, API client/data contracts, grouping algorithm, and deployment
configuration are unchanged by the redesign.
