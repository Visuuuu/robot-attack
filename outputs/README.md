# Report results and figures

This directory archives the experimental datasets used in the Robot Attack report and the eight original PNG figures embedded in the final report. Earlier benchmark modes and later mobile-adversary demonstrations are separate experiments.

| Dataset | Contents |
| --- | --- |
| `results.json` | Baseline A–D runs and 20 Case C random-seed trials |
| `integrated_results.csv` | 690 earlier integrated Case D trials |
| `course_results.csv` | 63 configurable and course-extension trials |
| `presentation_demo_results.csv` | Five later mobile-adversary demonstrations |

## Figures

Figures 1–4 illustrate the implemented architecture and algorithms. Figures 5–8 show guard occupancy and experimental measurements.

| Figure | File | Basis |
| --- | --- | --- |
| 1 | [System architecture](figures/01_system_architecture.png) | Implementation illustration |
| 2 | [Assignment and navigation](figures/02_assignment_and_navigation.png) | Algorithm illustration |
| 3 | [Robot state diagram](figures/03_robot_state_diagram.png) | Conceptual protocol states |
| 4 | [Movement message sequence](figures/04_movement_message_sequence.png) | Protocol illustration |
| 5 | [Possible final outcomes](figures/05_possible_final_outcomes.png) | Guard occupancy rules and mobile demo results (not probabilities) |
| 6 | [Case C completion time](figures/06_case_c_completion_time.png) | `results.json` |
| 7 | [Case D fault tolerance](figures/07_case_d_fault_tolerance.png) | `integrated_results.csv` |
| 8 | [Communication overhead](figures/08_communication_overhead.png) | `course_results.csv` |

## Reproduce the data

From the repository root, with the Python environment active:

```bash
python3 run_cases.py --seeds 20
python3 -m experiments.evaluate_integrated --seeds 10
python3 -m experiments.evaluate_course
```

The five mobile outcomes can be reproduced from the dashboard's **Possible final outcomes** section. The report figures are archived PNGs prepared separately from these datasets; the evaluation commands produce numerical results, not the PNGs. Keep this report snapshot if new experiments produce different results.
