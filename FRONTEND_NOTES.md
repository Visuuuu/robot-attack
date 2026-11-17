# Implementation 17B — React dashboard

## Installation

Extract this patch at the existing robot-attack repository root. This adds `frontend/` and `FRONTEND_NOTES.md`. It does not change Python simulation files or the FastAPI backend.

Terminal 1 — install/start the existing FastAPI backend:

```bash
python3 -m pip install -r requirements-api.txt
python3 -m uvicorn api.main:app --reload --port 8000
```

Terminal 2 — run React/Vite:

```bash
cd frontend
npm install
npm run dev
```

Visit `http://127.0.0.1:5173`.

Optional:

```bash
npm test
npm run build
```

The dashboard assumes the API response format implemented in 17A (`initial_robots`, `timeline`, `grid`, `target`, `surrounding_cells`, `metrics`). Vite runs locally on port 5173. FastAPI CORS already allows `http://localhost:5173` and `http://127.0.0.1:5173`.

## What playback means

- The *event index slider* advances through the Python engine's processed event trace; it does not interpolate in-between movement positions.
- A robot is shown at its new position only after a `move_completed` event. Robot intentions and ongoing movement are not shown.
- `MESSAGE_DELIVERY` events are displayed as delivered messages; the summary's message count may represent sent messages, and can legitimately differ.
- A/B/C/D switch triggers a new API run. C/D seed selects a repeatable scenario. Speed adjusts wall-clock playback, not simulation-time semantics.
- For B/C/D, the target is hidden until a `TARGET_FOUND` delivery event. Case D's restricted run may not generate that event; this display choice does not mean the target was not discovered. We should add an explicit target-sensed event in a later event schema revision.
- Robot status is only shown as final status at the last replay event. Intermediate status changes are not present in backend event captures.
- Case D is explicitly identified as a restricted post-perimeter attacker scenario, not a general physical-defense or Byzantine-safety proof.
- The React frontend **never** computes robot paths, arbitrates collisions, or sets assignments.

## Known limitations

- This is complete-trace loading, not real-time server streaming. Huge traces may be costly to replay because the UI reconstructs state from the beginning at each event index.
- The API caps recorded events; truncated traces are flagged.
- The replay clock comes from event timestamps. Case D completion/attack timing comes from the backend's reported metrics and should be interpreted separately.
- State is held in the browser; a reload starts a fresh run.
