# Implementation 17A — FastAPI event-replay backend

This patch introduces an HTTP API for the existing Robot Attack simulation. It does not
replace `run_cases.py`, robot classes, message protocols, or the simulator's movement rules.

## Installation (from the project root, with the virtualenv active)

```bash
python3 -m pip install -r requirements-api.txt
python3 -m unittest tests.test_api -v
python3 -m unittest discover -s tests -v
python3 -m uvicorn api.main:app --reload --port 8000
```

Try these URLs in a browser after starting the server:

- http://127.0.0.1:8000/docs (interactive API docs)
- http://127.0.0.1:8000/api/health
- http://127.0.0.1:8000/api/cases
- http://127.0.0.1:8000/api/simulations/A
- http://127.0.0.1:8000/api/simulations/B
- http://127.0.0.1:8000/api/simulations/C?seed=17
- http://127.0.0.1:8000/api/simulations/D?seed=17

Allowed seeds are 0 to 100000. The seed only applies to Cases C and D.

## Response structure

`GET /api/simulations/{case}` executes the existing simulation once and returns:

- `grid`, `target`, `surrounding_cells` — environment visualization metadata.
  The server knows the target because it is the simulator; this does **not** mean the robots know it.
- `initial_robots` — initial positions and statuses when registered.
- `timeline` — ordered, real events popped from the simulation scheduler:
  `message` (including START_POSITION / TARGET_FOUND / CELL_REQUEST / CELL_GRANT /
  etc.) or `move_completed` (a committed one-cell movement).
- `final_robots` — final robot states for replay-validation.
- `metrics` — values measured by existing simulations.
- `success`, `surrounded`, `status`, `note`, `error` — explicit outcome.
- `events_processed`, `events_truncated` — trace completeness.

Example event:

```json
{"index": 14, "time": 0.02, "type": "message", "sender": "R2", "receiver": "R1", "message_type": "CELL_GRANT", "content": {"number": 1, "clock": 4}}
```

Example movement event:

```json
{"index": 20, "time": 1.02, "type": "move_completed", "robot_id": "R1", "from": [1, 1], "to": [2, 1]}
```

Cell coordinates are 1-based, matching the Python simulation.

## React implementation contract

Load a selected case's JSON and render `initial_robots` on the grid. Advance the playback
cursor through `timeline` sorted by `index`. On `move_completed`, update that robot's
position. On `message`, show sender, receiver, type, and clock/content in the log.
Do not independently calculate a robot's path or invent message traffic. The frontend
should provide play/pause/step/speed controls by changing the local playback cursor.

The trace records delivered messages, not all outbound attempts. The API currently runs
the entire simulation before returning; it does not yet provide a live SSE/WebSocket stream.

## Concurrency, fault handling, and limits

- The tracing adapter temporarily observes `SimulationEngine.register_robot` and
  `SimulationEngine.process_next_event`, preserving the normal engine processing. A
  process-local lock prevents trace contamination if two HTTP requests arrive together.
- This lock only covers one Python process; don't deploy with multiple API workers until
  you replace the temporary instrumentation with engine-native observer hooks.
- Replays cap the recorded timeline at 20000 events to limit response size. The
  simulation still processes any additional events. Check `events_truncated`.
- Case D is a **restricted demonstration** where the attack on physical guard cells
  occurs after perimeter formation. It cannot be presented as a general guarantee
  against early malicious intrusion. It also does not authenticate sender IDs.
- When the underlying simulator raises an exception, the response includes
  `status=ERROR` and details in `error`; incomplete runs are not silently labeled success.
- CORS is configured for local Vite development on port 5173. This API is for local demos,
  not authenticated public production deployment.

## Git commands after local validation

```bash
git add api/__init__.py api/main.py api/simulation_service.py requirements-api.txt tests/test_api.py API_BACKEND_NOTES.md
git commit -m "Added FastAPI backend for simulation event replay"
git push origin main
```
