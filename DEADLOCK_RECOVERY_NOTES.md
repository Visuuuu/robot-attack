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
