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
