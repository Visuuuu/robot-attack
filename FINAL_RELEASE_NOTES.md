# Robot Attack — Integrated final-candidate update

## Installation

This archive is a **source overlay**: copy its files into the existing project root, preserving folders. Make a Git commit or backup first. It includes and supersedes both the Case D authentication and recovery patches from the previous conversation.

From the project root:

```bash
python3 -m unittest discover -s tests -q
python3 case_d_hardened.py
python3 run_cases.py --seeds 20
python3 evaluate_final.py --seeds 20
```

The last command generates a JSON report and a CSV table. Use the actual run outputs when reporting performance; do not treat seeded tests as universal guarantees.

## What changed

- Case D simulated radio channels bind sender identity to the exact registered robot object, rejecting stolen IDs.
- Case D timeout handling cancels old requests and retries; after repeated failure it reports `STALLED`, never false success.
- A defender tracks cell-specific peer grants and *defers* a second conflicting grant until the first grant is released. This strengthens local **reservation safety** and is tested with competing requests.
- Case D hardened demonstration can vary grid dimensions and an interior target (at least two cells from borders); it intentionally uses four nearby benign robots and one Byzantine robot, not unrestricted random starting positions.
- Stress experiments cover multiple seeds, dimensions, malformed messages and competing requests.

## Guarantees and remaining open problems

**Verified in this patch's tests:** identity spoofing through public transport APIs is rejected; the tested benign voter does not issue simultaneous conflicting grants for a cell; message silence produces a bounded `STALLED` outcome; and the constrained perimeter formation completes for tested layouts and seeds.

**Not established:** full Byzantine consensus, unrestricted Case D completion, guaranteed recovery from permanent obstruction, collision-free operation independent of the physical simulator in all possible executions, early malicious intrusion prevention, or scalability to arbitrary malicious counts. One robot's truthful-looking position update can still be false if it is Byzantine. An attacker starting at an unguarded target-adjacent cell cannot be physically excluded without stronger starting/actuation assumptions. `k >= 3f+1` is not by itself a physical defense guarantee; the perimeter must also have enough benign occupants.

The assignment requires four cases, no robot global clock, direct communication, and no centralized coordination. Engine event scheduling/occupancy are environment mechanisms; robots make reservation and target-claim decisions. The restricted Case D variant is an intentionally documented partial implementation of the general fault-tolerance requirement.

## Notes for report / presentation

Distinguish **safety** (never duplicate conflicting grants by one benign voter), **liveness** (temporary silence can recover; permanent silence can stall), and **Byzantine safety** (not fully proved). The `TARGET_CLAIM` 3-vote rule is a restricted corroboration rule based on authentic IDs and sensors, not a standard PBFT protocol. The demo's post-perimeter intrusion is physically stopped by occupied cells in the engine, not a proven predictive defense algorithm.
