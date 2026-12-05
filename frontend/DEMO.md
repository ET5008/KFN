# KFN 2-minute demo

## Start the frontend

From the repository root:

```bash
cd frontend
npm install
VITE_MOCK=true npm run dev
```

Open the Vite URL printed in the terminal (normally `http://localhost:5173`).

For the live Django API:

```bash
cd frontend
npm run dev
```

This uses `/api` and the Vite proxy in `vite.config.ts`, so Django should be running on port 8000.

## Click path

1. Open the Databricks App and show the Roster. Confirm there are 16 seeded people.
2. Mark the demo attendees present, set `k = 3`, and generate a preview.
3. Confirm the preview. Repeat for two more rounds so the graph has history without repeats.
4. Open History and show that each round contains named groups.
5. Open Visualizer and switch between Graph and Heatmap. Point out latest-round highlights.
6. Return to the Roster, set `k = 2`, and preview or confirm a one-on-one round.
7. Close: KFN deliberately expands circles, using confirmed meeting history to choose people they have not met.
