# Advanced Case D — Authenticated Quorum Certificates and Adversarial Evaluation

## Install

Overlay the files in this ZIP on the current `robot-attack` project. The overlay expects the **integrated final candidate** already applied. Copy individual files, **do not replace whole directories**. Back up/commit first. It adds an **advanced, separate** Case D executable and extends `evaluate_final.py`; it does not change the Case A/B/C demos or switch the React dashboard's existing Case D playback.

From project root, with Python 3.10+:

```sh
python3 -m unittest discover -s tests -q
python3 case_d_certified.py
python3 evaluate_final.py --seeds 20
```

Expected for this frozen test environment: **138 tests passed**; certified experiment reports `surrounded=True`, `agreement=True`, `certified=True`, `quorum=4`; evaluation **320/320** *restricted certified* trials, across 7x7, 8x10, 9x9, 11x7, seeds 0–19, and four scenarios (baseline, duplicated messages, delayed votes, silent R5). This count is not 320 distinct arbitrary robot layouts; all layouts use four predefined, one-step-from-perimeter defender starts, shuffled by seed. Outcomes on another code revision may differ.

## Design and course connection

* **Identity-bound messaging** (`simulation/authenticated_messaging.py`, from prior overlay). Sender IDs cannot be forged through normal network send calls; this models trusted radio identity and is **not digital-signature security**.
* **Sensor corroboration.** A benign defender prepares a target coordinate only after `f+1` different authenticated sensor claims. With at most `f` Byzantine senders, at least one such claim must be benign and based on actual target adjacency. This requires reliable sensors and no false benign claims.
* **Two-phase authenticated voting** (`simulation/case_d_agreement.py`). Each benign robot prepares at most one value for a topic and epoch, commits only after `n-f` matching prepare votes, and decides only after `n-f` matching commit votes. For `n >= 3f+1`, two `n-f` quorums intersect in at least `n-2f >= f+1` identities, so at least one honest participant is shared. No two honest decisions can conflict *provided honest vote-once and authentic membership*. In the demo `n=5`, `f=1`, quorum=`4`.
* **Cell safety** (`simulation/case_d_safety.py`) adds an engine-independent test model: one honest vote/lock per destination, with a `n-f` grant-certificate check. This supports the safety argument but is **not wired into the physical movement code**. Physical movement continues to use the earlier cell reservation/retry implementation and engine backstop.
* **Fault injection** (`simulation/authenticated_fault_messaging.py`) preserves sender identity under drops, duplication, added delays, and sender/receiver crashes; scenarios are deterministic for regression evidence.
* **Feasibility checks** (`simulation/case_d_safety.py`) are offline evaluation helpers, not information supplied to robots. For interior target, at least 4 surviving honest robots are needed to occupy the four neighbor cells.
* **Assignment record voting** is available in the generic `CertifiedVoteState(topic='assignment')` and unit-tested with conflicting proposals. It is NOT yet integrated as pre-movement assignment commitment for Case D, and a Byzantine node may lie about its start position. Therefore the final-position agreement assignment requirement is not universally solved.

## Assumptions and limitations — important for oral defense

The certified runner `case_d_certified.py` is **still a restricted Case D scenario**: five known members, four honest defenders with cardinal starting cells two steps from target, one Byzantine R5, trusted message sender identity, honest sensor readings, and eventual delivery of enough honest messages. The geometric center is an *exploration heuristic*, not a leaked target coordinate; however the selected starts are unusually favorable and the attacker is not free to reposition arbitrarily before the guards arrive. Only dimension and seed change in the current sweep.

This is **not full PBFT**. There is no primary election, view change, general replicated state machine, or guarantee of termination under unbounded network delay. Quorum safety and conditional progress are distinguished. The `max_retries` cap can still lead to `STALLED` in permanently blocked situations. Loss of a required honest defender can make an interior surround physically impossible with four defenders.

The physical **early-intrusion impossibility** remains: when the target is unknown and a malicious robot reaches an unguarded neighboring cell before any defender can, communication cannot retroactively prevent that. The old suite contains a negative example.

Test coverage **does not prove** Byzantine-safe movement for arbitrary `k`, `f`, unknown positions, grid sizes, or malicious actions. Do not claim 100% general Case D compliance from the restricted sweep.

## Components added or changed in this overlay

- `simulation/case_d_agreement.py` — reusable authenticated n-f prepare/commit state and certificates
- `simulation/case_d_certified.py` — certified Case D defender
- `case_d_certified.py` — executable certified five-robot scenario
- `simulation/case_d_safety.py` — isolated protocol safety and feasibility models
- `simulation/authenticated_fault_messaging.py` — authenticated fault-injection transport
- `tests/test_case_d_certified.py` — tests for agreement, equivocation, ordering, quorum, identity, contention, and feasible/infeasible scenarios
- `evaluate_final.py` — adds certified sweep and `evaluation_results_certified.csv`

The evaluation script also writes `evaluation_results.json` and `evaluation_results.csv`. Generated results should normally stay out of Git unless deliberately included as final experimental artifacts.
