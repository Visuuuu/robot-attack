# Robot Attack — Development Notes


---

## Source: API_BACKEND_NOTES.md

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



---

## Source: CASE_D_HARDENING_NOTES.md

# Implementation 16 — Case D Message Validation and Threat-Model Audit

## Changes

- `HardenedCaseDDefender` validates peer membership and the structure of received protocol messages before processing them.
- Rejects messages with malformed positions, timestamps, request numbers, and unrecognized message types.
- Reuses the existing distinct-sender target-claim mechanism; repeated identical claims by one sender count once.
- `case_d_hardened.py` demonstrates attacks with inconsistent false target claims, invalid positions, malformed grant values, and unknown message types.
- Ten new regression tests cover individual message-validation behaviors, thirty seeded restricted configurations, a minimum-benign-robot feasibility counterexample, and successful early intrusion.

## Important scope

This is a **message-input hardening layer**, not a complete PBFT implementation. It does not solve Byzantine agreement under arbitrary faults or generalized physical defense. The provided `Messaging.send_message(sender_id, ...)` API accepts a string sender ID, so it is not an authenticated transport. An attacker able to spoof multiple honest sender IDs can defeat naive vote counting. Sender authentication and replay protection require a redesigned transport / identity model. Input validation does **not** authenticate senders.

For an interior target with four orthogonal neighbor cells, at least four *benign* robots must be available to form a benign-only guard perimeter. The assignment's `k >= 3f + 1` alone is insufficient: `k=4, f=1` leaves only three benign robots.

The prototype uses `k=5, f=1` with four benign robots initially restricted to cells two steps from the target. Physical protection only becomes effective once the guard cells are occupied. The test deliberately shows that an intruder can reach a target-neighboring cell before the guards arrive. That negative result remains unresolved.

The demo neither performs unrestricted distributed exploration nor proves fault-tolerant consensus. The no-global-clock assignment assumption still applies: robot Lamport clocks are local to each robot, whereas the engine virtual clock schedules events.

## Commands

```bash
python3 case_d_hardened.py
python3 -m unittest discover -s tests -p 'test_case_d_hardening.py' -v
python3 -m unittest discover -s tests -v
```

## Validation

Ten new tests passed in the isolated matching environment. In the most recent combined available snapshot, 52 tests passed. Test counts in the user's local repository can differ because the combined snapshot does not include every earlier test. Run the complete tests locally before committing.

## Next technical priorities

1. **Authenticated peer identity**: replace string-sender trust with a per-process transport interface and a capability or signature-based sender verification scheme.
2. **Quorum safety proof and message epochs**: verify conflicting reservations can't both become authorized, including Byzantine equivocation and stale replays.
3. **Physical defense timing**: define early intrusion semantics and what can be guaranteed in the absence of advance warning.
4. **Broader Case D exploration and assignment**: remove the restricted near-target starts and test benign feasibility and failure outcomes.



---

## Source: CASE_D_NOTES.md

# Case D — restricted Byzantine prototype

This patch is a **fault-injection experiment**, not a complete solution to assignment Case D.

## Tested assumptions

- 7×7 grid; passive target at (4,4); four honest robots and one malicious robot (`k=5, f=1`), satisfying `k >= 3f+1` **and** providing four honest robots to guard an interior target.
- The simulator selects four honest starts by shuffling `(2,4), (4,6), (6,4), (4,2)`. These are **not unrestricted random starts** as required in general Case D.
- Each robot knows only its own initial position. Robots know the peer ID roster for communication, not their peers' starting positions or which peer is malicious.
- Sender identities are assumed authentic; the transport/fault harness must not permit impersonation. This is **not implemented cryptographically**.
- At most one malicious robot. Malicious R5 sends different false target reports to different robots, lies about its initial position, and refuses to reply to cell-reservation requests.
- Honest robots explore one step toward the **public geometric grid center**, not a provided target coordinate. A target sensor reveals the target only from an orthogonally adjacent cell.
- Honest robots accept a reported target location only after three distinct ID claims (`2f+1`). Honest robots send such claims only after directly sensing the target.
- To tolerate one unresponsive peer, honest robots require three peer grants from four peers, plus their own vote: a four-of-five reservation quorum. This adaptation has **not been proved safe or live** under arbitrary concurrent requests and Byzantine actions.
- After honest robots form a perimeter, the malicious robot attempts a route to one guarded neighboring cell. The environment rejects physically occupied destinations, as it would for any robot.

## Demonstrated / not demonstrated

**Demonstrated:** Honest robots can ignore false target rumors without a quorum, continue making a move despite one silent peer, and physically block an intruder from *entering a guarded adjacent cell after the perimeter has formed* in this fixed configuration.

**NOT demonstrated:** Case C-like random starting points across the entire grid, full exploration, Byzantine agreement on assignments, Byzantine-resilient cell locking for arbitrary concurrent conflicts, detection of who is malicious, prevention of intruders reaching the target **before** the perimeter forms, robustness to impersonation, crash/loss/reordering, or physical defense against multiple colluding attackers.

The target cell itself is always impassable to **all** robots by the engine's physical rules; the meaningful protection test is whether a malicious robot reaches an **adjacent** cell.

**Critical limitation:** The four honest starting positions are deliberately one step from distinct guard cells, so this test does not establish that the full task is solvable with arbitrary starts. Never describe these tests as proof of Byzantine-fault-tolerant robot coordination.

## Run

```bash
python3 case_d.py
python3 -m unittest tests.test_case_d -v
```

## Next necessary work

1. Fix Case C blocked paths and failed random seeds with obstacle-aware exploration.
2. Give Case D a true Byzantine-aware assignment protocol and explicit membership assumptions.
3. Implement or specify a proved reservation/grant protocol under Byzantine equivocation, and test conflicting requests.
4. Model attacker movement throughout exploration, and report defensive failures instead of delaying the attacker until guarding finishes.
5. Vary `k`, `f`, grid dimensions, target positions, and adversarial strategies.



---

## Source: DEADLOCK_RECOVERY_NOTES.md

# Implementation 14 — Case C decentralized recovery (prototype)

## Purpose

Improve Case C's completion rate without granting robots access to the simulator's global occupancy map. The baseline had 7/20 successful seeds after the target-cell routing fix, with most other runs stopping on mutual waits.

## Files in this patch

- `simulation/case_c_robot.py`: Case C-only protocol changes (no replacement of token or Case A/B/D classes)
- `tests/test_case_c_deadlock_recovery.py`: six new regression tests
- `tests/test_case_c_routing_fix.py`: updates the now-obsolete deadlock expectation
- `tests/test_case_runner.py`: updates the now-obsolete expectation that a random seed MUST fail

## Local decisions and exchanged information

- A robot starts knowing its own position only; peers' initial positions arrive in `START_POSITION` messages.
- Before exploring, it waits for those initial messages. Peer identifiers are known for addressing (existing Case C assumption).
- Peers announce subsequent positions in `POSITION_UPDATE` messages. A robot tracks these messages in local `peer_positions` and `peer_requests` dictionaries. It does not inspect `engine.occupied_cells`.
- Breadth-first search selects a neighboring step that avoids the robot's locally known occupied/requested cells and, after discovery, the known target cell.
- Requests for destinations use the same logical timestamps as the earlier reservation protocol.
- On locally scheduled retries, the robot sends a `CELL_CANCEL`, invalidates the previous request number, and replans. Late grants for canceled requests are ignored.
- During exploration, a robot skips a waypoint after too many movement attempts instead of endlessly oscillating around it. A total-move safety bound and finite retry bound prevent unlimited local retries.
- The physical simulation engine retains its last-resort rule prohibiting target entry and duplicate occupancy. It does not choose destinations or resolve reservation conflicts.

## Limitations

This is a **heuristic recovery protocol**, not a formal proof of distributed mutual exclusion or deadlock freedom. The message network is still reliable, non-Byzantine, and uses the same small delay. Fully arbitrary grid sizes, robot counts, failure models, and dynamic malicious participants are not established by these tests. Exploration regions remain preconfigured by robot ID.

A physical movement rejection is treated as a retryable conflict, not as proof of correctness. The retries and move limits can terminate with `STALLED` on harder configurations instead of making unbounded progress. Completion is measured independently by the diagnostic runner.

## Results tested against the matching Python simulation environment

- **Before patch:** 7 successes out of seeds 0–19, 13 incomplete, 0 invalid-movement exceptions.
- **After patch:** 20 successes out of seeds 0–19, none incomplete/error.
- Additional exploration: 1,000 successful configurations for seeds 0–999, 7x7 grid, four benign robots, center target.
- These results are fixed-size randomized regression experiments, **not** a guarantee for arbitrary configurations or Byzantine attacks.

## Verify on your machine

```bash
python3 run_cases.py --seeds 20
python3 diagnose_case_c.py
python3 -m unittest discover -s tests -v
```

Do not delete the previous `diagnose_case_c.py`: it remains useful to inspect active wait cycles after a run. Its earlier example seed 5 should now finish.



---

## Source: FRONTEND_NOTES.md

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



---

## Source: INTEGRATION_NOTES.md

# Implementation 12 — Integrated runner and reliability baseline

This package adds only a runner and tests; it does not overwrite the existing A-D implementations.

## Run

From the project root, with all prior patches installed:

```bash
python3 run_cases.py
python3 run_cases.py --seeds 20
python3 -m unittest discover -s tests -v
```

The runner writes `results.json` unless `--output FILE` is supplied. Each run is isolated (fresh robot instances and event engine) and exceptions are recorded as ERROR rather than treated as passes.

## Verified in a compatible integration workspace

- Case A: PASS, 20 moves, 5.11 time, 180 messages
- Case B: PASS, 40 moves, 11.23 time, 363 messages
- Case C seed 17: PASS, 13 moves, 6.12 time, 132 messages
- Case D seed 17: RESTRICTED_PASS, 4 defender moves, 1.03 time to perimeter, 82 messages
- Case C random seeds 0 through 19: 6 PASS, 8 INCOMPLETE, 6 ERROR

The six Case C errors attempted to move into the target cell (4,4). This is a routing/sensing bug, **not evidence to weaken the physical collision check**. Incomplete outcomes indicate progress/liveness problems.

Case D results are **not** a general Byzantine guarantee. The malicious attempt is made only after four honest defenders occupy target neighbors. The prototype does not prove physical protection before perimeter formation.

## Next design priority

Correct sensing and route planning to avoid target cell; implement occupancy-aware waypoint selection and robust exploration/termination on random starts. Then stress-test many seeds again. Validate decentralized knowledge boundaries; keep environment state private to simulation infrastructure.



---

## Source: RELIABILITY_NOTES.md

# Implementation 15 — Fault-injection and reservation-message robustness

## What this patch adds

- `simulation/fault_messaging.py`: configurable deterministic message duplication, message loss, extra delivery delay, delivery reordering, and fail-stop simulated communication loss.
- `simulation/reliable_reservation_robot.py`: a reservation robot subclass that deduplicates `CELL_REQUEST` messages by `(sender_id, request_number)`; repeated `CELL_GRANT` messages are already ignored via the pending-peers list in the base reservation protocol.
- `tests/test_coordination_reliability.py`: seven regression tests for duplicate requests, repeated grants, delayed delivery, delivery reordering, dropped grants, crashed peer communication, and concurrent nonconflicting movement.

## How to run

From the repository root:

```bash
python3 -m unittest tests.test_coordination_reliability -v
python3 -m unittest discover -s tests -v
```

Existing Case A–D files and baseline `simulation/messaging.py` are NOT replaced. Test failures due to unimplemented crash recovery are *expected behavior*: a robot that waits for all peers cannot advance when a peer crashes or its grant is lost. We document the observed liveness failure rather than misrepresenting it as fault tolerance.

## Fault model scope and constraints

`FaultMessaging.crash(robot_id)` prevents a crashed robot from sending new network messages and from receiving delivered messages. It does **not** stop callbacks or in-progress physical movements already scheduled for that robot. For full crash-stop physical semantics, the simulator must model crash events and enforce robot failure state consistently at every robot callback.

The deduplicating subclass is intentionally separate from the older `ReservationRobot`; existing Case A–D modules are not automatically upgraded. For a robust implementation across all cases, the deduplication and stale-message rules must be integrated into the shared protocol or applied through appropriate inheritance to B/C/D, with regression testing.

Message loss and crashes can cause indefinite waiting. No timeout, retry, membership-change, or recovery protocol is implemented here. Delayed and out-of-order `POSITION_UPDATE` messages are not yet proven safe for general route planning. The subclass also grows its seen-request set without bounds; a production design would need a safely compacted ID history.

Physical occupancy is still checked by the simulator; this remains an environmental safety backstop, not a decentralized movement decision. This is a repeatable experiment harness, **not** proof of fault-tolerant distributed mutual exclusion.

## Validation performed

- Seven new tests passed.
- The 42 tests present in the isolated matching code workspace (including the seven new tests) passed. This workspace does not include every test file that exists in the user's PyCharm repository; run the full suite locally.



---

## Source: ROUTING_FIX_NOTES.md

# Implementation 13 — Case C safety patch and deadlock diagnosis

## What changed

- Case C's `choose_next_position` handles `SURROUND` with a shortest-path search that treats the **known** target cell as impassable. It no longer uses the old row-first route during surrounding.
- A robot that senses the target before receiving the complete peer roster stops exploring and waits for the roster instead of continuing a path into the target.
- `diagnose_case_c.py` is an **offline read-only diagnostic**. It finds circular wait dependencies among robots after a run. It must never grant permission or affect robots' decisions.

## Results from isolated matching simulation code

20 random seeds (0–19):

| Outcome | Before | After |
| --- | ---: | ---: |
| Surrounded | 6 | 7 |
| Incomplete | 8 | 13 |
| Invalid move exception | 6 | 0 |

This is primarily a **safety improvement**. It does NOT solve Case C's liveness/deadlock problem. Seed 5 has two wait cycles, R1/R2 and R3/R4, in which robots want to enter one another's occupied cells.

## Run

```bash
python3 case_c.py
python3 run_cases.py --seeds 20
python3 diagnose_case_c.py
python3 -m unittest discover -s tests -v
```

## Next work

Define and test a decentralized request cancellation, replanning, and deadlock-avoidance protocol. Avoid using the simulation engine's global occupancy map as robot knowledge. Then run larger seed sets.

