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
