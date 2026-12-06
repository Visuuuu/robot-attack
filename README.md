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
