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
