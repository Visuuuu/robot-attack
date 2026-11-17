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
