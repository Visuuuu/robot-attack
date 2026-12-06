# Robot Attack — Distributed Coordination Simulation

**CSCI 652 · Distributed Systems**

A simulation of independent mobile robots coordinating over a simulated wireless network to discover and surround a static target on a two-dimensional grid. Robots exchange messages and make local decisions without a central command. The project aims to avoid collisions, agree on guard positions, and reduce movement and completion time while tolerating selected faults.

## Assignment scenarios

| Case | Initial knowledge and objective |
| --- | --- |
| A | Target and all starting positions are known. Coordinate movement to guard cells. |
| B | Target is unknown; starting positions are known. Discover and surround it. |
| C | Target is unknown; starts are random and each robot initially knows only its own position. |
| D | Case C with malicious robots. Attempt to protect the target using Byzantine-aware coordination. |

The configurable A–C modes and integrated D2 mode support different grid sizes and robot populations. D2 is the advanced implementation of Case D, not an additional assignment case.

## Run locally

Requirements: Python 3.10+, Node.js and npm.

**Terminal 1 — Python / FastAPI** (from the repository root):

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements-api.txt
python3 -m uvicorn api.main:app --reload --port 8000
```

Reuse `.venv` if it already exists.

**Terminal 2 — React / Vite** (from the repository root):

```bash
cd frontend
npm ci
npm run dev
```

Open [http://localhost:5173/](http://localhost:5173/).

## Dashboard

- **Preset simulations:** reproducible scenarios and communication, crash and Byzantine fault configurations.
- **Custom arena:** select a case, grid dimensions (5–15 per axis), robot count and target/start positions. A–C support up to 10 robots; D2 supports up to 16 robots and five malicious robots, subject to validation.
- **Possible final outcomes:** five executable Case D demonstrations, from successful defense to complete malicious takeover.

Cyan ghosts represent benign robots, red ghosts represent malicious robots, and gold represents the target. These markings are spectator information only. The backend runs the discrete-event simulation first; the dashboard then replays its recorded execution. Custom placements are test overrides for random deployment, not additional knowledge given to the robots.

## Distributed design

Robots use message passing, logical clocks, distributed cell reservations, target discovery and BFS-based navigation. Integrated Case D adds authenticated messages, quorum-certified decisions and assignment agreement. Course extensions include bounded acknowledgements and retransmission, wait-for cycle detection and yielding, PBFT-inspired primary rotation, and local checkpoint restart.

The simulation engine schedules events, enforces physical collision constraints and measures outcomes; it does not choose assignments or routes for robots. Robots have no shared protocol clock. The model assumes direct wireless reachability, one time unit per neighboring-cell move and small message transmission delays.

## Reproduce experiments

Run from the repository root:

```bash
python3 run_cases.py --seeds 20
python3 -m experiments.evaluate_integrated --seeds 10
python3 -m experiments.evaluate_course
```

Generated JSON and CSV results are saved in `outputs/`. Metrics include completion time, movement, message overhead, agreement and authorization safety. Earlier protocol modes remain available for reproducible comparisons.

## Repository layout

```text
simulation/    Core robot protocols, communication and simulation engine
scenarios/     Case A–C and Case D runners
experiments/   Reproducible performance and fault evaluations
api/           FastAPI simulation interface
frontend/      React dashboard and playback
run_cases.py   Baseline evaluation entry point
```

## Assumptions and limitations

The protocols assume a known peer roster; dynamic membership discovery is outside scope. Normal integrated Case D requires `k >= 3f + 1`, at least four benign robots and an interior target. Explicit beyond-bound demonstrations are negative experiments. In mobile mode, any malicious entry into a guard cell records a breach; the observer stops on a fully occupied compromised perimeter, successful certified defense, or execution exhaustion. A breach is not disclosed to benign robots by the observer.

Quorum agreement does not guarantee physical protection from early intrusion. Permanent obstruction, excessive faults and unfavorable layouts may prevent completion. Deadlock recovery is best-effort, not a universal deadlock-freedom guarantee. Primary rotation and checkpoint restart are scoped course implementations, not full PBFT or global rollback recovery. Experimental safety audits are evidence for tested configurations, not a proof for every execution.
