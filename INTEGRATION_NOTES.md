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
