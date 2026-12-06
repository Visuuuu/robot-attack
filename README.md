# Robot Attack — Distributed Coordination Simulation

CSCI 652 Distributed Systems course project. Independent robot agents coordinate through simulated wireless messages to discover and surround a static grid target. The simulation engine models physical movement, event scheduling and measurement; it is not a central assignment coordinator.

## Run the project

From the repository root (Python 3.10+ and Node.js/npm):

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements-api.txt
python3 -m unittest discover -s tests -q
```

If the virtual environment is already set up, reuse it. For the dashboard, use two terminals:

```sh
# Terminal 1 — from repository root
source .venv/bin/activate
python3 -m uvicorn api.main:app --reload --port 8000
```

```sh
# Terminal 2 — from repository root
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173/. Run `npm test` and `npm run build` from `frontend/` to verify the dashboard.

## Scenarios and experiments

| Case | Initial knowledge and objective |
|---|---|
| A | Target and robot starting positions known |
| B | Unknown target; robot starting positions known |
| C | Unknown target; random starts, initially only own position known |
| D | Unknown target and random starts with Byzantine participants; conditional defense |

Known authenticated membership is an explicit assumption in the implemented protocols; unknown team-size discovery is not implemented. Baseline and advanced modes are retained for reproducibility. D2 is the integrated Byzantine-aware mode. The configurable A–C options and D2 course modes are available in the dashboard.

Run these commands from the root:

```sh
# Baselines and Case C stress test
python3 run_cases.py --seeds 20
# Configurable A–C example
python3 -m scenarios.abc --case C --rows 8 --cols 10 --robots 6
# Integrated Case D and course extensions
python3 -m scenarios.case_d --fault course
python3 -m scenarios.case_d --fault course_loss
python3 -m scenarios.case_d --fault course_restart
# Reproduce experimental results
python3 -m experiments.evaluate_integrated --seeds 10
python3 -m experiments.evaluate_course
# Historical restricted and certified Case D evaluation
python3 -m experiments.evaluate_final --seeds 20
```

Generated CSV/JSON files default to `outputs/` (ignored by Git); keep a copy for the final report. Custom `--output` paths remain supported. Existing experiment definitions and metrics are unchanged.

## Custom arena and arcade dashboard

Select **Custom arena** in the SETUP dropdown for any case. Enter grid dimensions (5–15 rows/columns), robot count (1–10 in A–C, 1–16 in D, with sufficient perimeter coverage), and a Case D fault bound (1–5). Choose the target or an individual robot token and click a cell to place it. Coordinates are one-based. Randomize positions explicitly or use the runner defaults (seeded random starts for C/D). The last `f` robot identities are designated faulty in D; the within-budget crash configuration substitutes a scheduled crash for one Byzantine identity. Custom D always uses the integrated D2 protocol. All preset demonstrations remain available.

The editor sends JSON to `POST /api/simulations/custom`. The API validates dimensions, distinct free starting cells, target location, perimeter capacity and Byzantine bounds before running the existing scenario. Case D requires an interior target and four benign robots. Manual placement in C/D is a custom test override for random deployment, not extra initial knowledge for the robots. The arcade ghost icons and optional spectator target reveal are observer annotations only; no extra information is sent to robot processes. The display replays actual engine events. Benign robots are cyan, malicious robots are red with a warning mark, and the static target is gold. Arbitrary starts may legitimately produce incomplete runs.

## Repository structure

- `simulation/` — eight implementation modules: world, engine, messaging, robot, search, agreement, byzantine and byzantine_legacy.
- `scenarios/abc.py` — Cases A–C, including baseline and configurable runs.
- `scenarios/case_d.py` — integrated and historical Case D modes.
- `experiments/` — repeatable evaluation scripts and diagnostic utilities.
- `api/` — FastAPI adapter for simulation and replay.
- `frontend/` — React/Vite dashboard and replay tests.
- `tests/` — Python regression, safety and fault tests.
- `docs/DEVELOPMENT_NOTES.md` — consolidated technical notes, release evidence and limitations; earlier notes describe historical modes.
- `outputs/` — generated local results (not source code).

## Protocol scope and limitations

The integrated simulation demonstrates authenticated message passing, quorum-certified target and assignment decisions, distributed cell ownership, Lamport event ordering, local replanning and yielding. The course extensions demonstrate bounded ACK/retry delivery, advisory wait-for cycle detection, quorum-approved primary rotation for deterministic proposals, and local checkpoint restart at safe movement boundaries.

This is not full general-purpose PBFT, Byzantine atomic broadcast, or global rollback recovery. Known membership, bounded startup delivery, accurate benign sensing and sufficient surviving benign robots are assumptions. A fixed-epoch quorum protocol and immutable votes constrain conflicting decisions; the simulator retains an independent physical backstop. Safety audits are test evidence, not universal proofs. Permanent obstruction, arbitrary faults, and early physical intrusion can prevent successful completion; negative runs are retained in the evaluation. See the latest release section of the consolidated notes for details.

Historical module filenames in the consolidated development notes refer to earlier repository versions. The original protocol definitions and baseline comparison modes are retained in the grouped modules.

### Final mobile Case D demonstration

Select **Possible final outcomes** in the sidebar (or Presentation demos in SETUP) for five one-click, fixed-layout Case D runs covering all splits of four guard cells. Each button executes the actual backend with seed 17. The custom arena remains separate. Run switches to the single replay board; Choose another demo returns to the demos and Edit arena returns to the unchanged custom draft. The spectator target is revealed in presentation demos only by default. The time-based player processes communication batches and retains manual event stepping. Preset fault scenarios are unchanged.

- `mobile`: bounded local BFS exploration by malicious robots, local sensor discovery, and physical occupation of the discovered adjacent cell. Attackers may ignore quorum locks but cannot violate the engine's physical collision constraints. Their local exploration uses only their own visited cells, move feedback and adjacency sensor; their position announcements are not trusted certificates.
- `mobile_over_budget`: explicitly permits 4–5 actual attackers with at least four defenders, with k < 3f_actual+1 (maximum sixteen total). The protocol's configured bound remains floor((k-1)/3); the actual attacker count exceeds it, so this is a negative experiment, not a Byzantine guarantee.
- `DEFENSE_SUCCESS`: certified benign coverage without intrusion; `TARGET_COMPROMISED`: at least one malicious guard cell at any point; `FULL_TAKEOVER`: all four guard cells occupied by malicious robots; `DEFENSE_INCOMPLETE`: neither outcome achieved.

An attacker holds its discovered guard cell and has a bounded search budget of twice the grid area in move attempts; this is not a complete search guarantee or arbitrary adversarial planner. Guard-entry denials are passive simulator measurements. Existing evaluation scripts retain their previous scenarios and outputs; mobile experiments are additional demonstrations.

The mobile-mode experiment observer latches the first intrusion (including at time zero) without notifying any robot. It stops on a fully occupied compromised perimeter, or on a fully benign perimeter matching the certified assignment with no earlier intrusion. If pending events exhaust before either endpoint, it reports the breach or incomplete defense. Full takeover stops immediately at the fourth occupied malicious guard; pending events are intentionally unprocessed, not missing from the recorded trace. Other historical fault modes preserve their original execution/termination semantics for reproducible evaluation.

The 13/4 and 16/5 robot/fault configurations satisfy the numerical Byzantine bound, but the tested mobile layouts can still fail physical defense. A valid quorum bound does not guarantee the robots can physically reach every guard before an adversary.
