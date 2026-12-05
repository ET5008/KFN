# contracts/

Example JSON for every API request and response in SPEC.md section 5. These files are the
agreement between the frontend and the backend:

- **The frontend** runs against them with `VITE_MOCK=true` (see `frontend/src/api.ts`).
- **The backend:** `backend/api/tests/test_contract_shapes.py` checks that real responses keep the same keys and types.

Change a file here together with the matching types in `frontend/src/api.ts`; both test suites read these files.
Rounds 1 and 2 in these files are consistent with each other: `graph.json` is what you get after them.
