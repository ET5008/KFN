# contracts/

Example JSON for every API request and response in SPEC.md section 5. These files are the
agreement between lanes:

- **Lane D (frontend)** runs against them with `VITE_MOCK=true` (see `frontend/src/api.ts`).
- **Lane C (backend)** stub views return them, and `backend/api/tests/test_contract_shapes.py`
  checks that real responses keep the same keys and types.

Change a file here only after the lanes that use it agree, in the first 15 minutes if possible.
Rounds 1 and 2 in these files are consistent with each other: `graph.json` is what you get after them.
