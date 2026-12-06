"""Run existing Case A-D prototypes and report outcomes without hiding failures."""
import argparse
import contextlib
import io
import json
from pathlib import Path

from scenarios.abc import run_case_a
from scenarios.abc import run_case_b
from scenarios.abc import run_case_c
from scenarios.case_d import run_case_d


def run_one(case_name, seed=17, verbose=False):
    result = {"case": case_name, "seed": seed if case_name in ("C", "D") else None}

    try:
        # Older simulations print every scheduled event. Hide that long trace
        # unless explicitly requested; robot decisions are unaffected.
        if verbose:
            data = execute(case_name, seed)
        else:
            with contextlib.redirect_stdout(io.StringIO()):
                data = execute(case_name, seed)

        if case_name == "D":
            honest, malicious, engine, outcome = data
            result.update(outcome)
            result["success"] = bool(
                outcome["surrounded"] and outcome["agreed"]
                and outcome["intrusion_blocked"]
                and not outcome["attacker_reached_neighbor"]
            )
            result["status"] = "RESTRICTED_PASS" if result["success"] else "FAILED"
            result["note"] = "Attack happens after perimeter formation; this is not general Case D"
        else:
            if case_name == "A":
                robots, engine, target, grid = data
            else:
                robots, engine, grid, target = data
            required = set(target.get_surrounding_positions(grid))
            occupied = set(robot.get_position() for robot in robots)
            statuses = {robot.robot_id: robot.status for robot in robots}

            result["success"] = required.issubset(occupied)
            result["status"] = "PASS" if result["success"] else "INCOMPLETE"
            result["time"] = round(engine.current_time, 4)
            result["moves"] = sum(robot.moves_completed for robot in robots)
            result["messages"] = sum(robot.messages_sent for robot in robots)
            result["positions"] = {robot.robot_id: list(robot.get_position()) for robot in robots}
            result["robot_statuses"] = statuses
            result["pending_events"] = len(engine.events)

    except Exception as error:
        result["success"] = False
        result["status"] = "ERROR"
        result["error"] = str(error)

    return result


def execute(case_name, seed):
    if case_name == "A":
        return run_case_a()
    if case_name == "B":
        return run_case_b()
    if case_name == "C":
        return run_case_c(seed=seed)
    if case_name == "D":
        return run_case_d(seed=seed)
    raise ValueError("Case must be A, B, C, or D")


def run_all(seed=17):
    results = []
    for name in ["A", "B", "C", "D"]:
        results.append(run_one(name, seed))
    return results


def test_random_seeds(count):
    results = []
    for seed in range(count):
        results.append(run_one("C", seed))
    return results


def display(results):
    print("CASE | SEED | STATUS          | MOVES | TIME   | MESSAGES")
    print("--------------------------------------------------------")
    for item in results:
        seed = "-" if item["seed"] is None else str(item["seed"])
        moves = item.get("moves", item.get("defender_moves", "-"))
        time = item.get("time", item.get("defense_time", "-"))
        messages = item.get("messages", "-")
        print(f'{item["case"]:4} | {seed:4} | {item["status"]:15} | '
              f'{str(moves):5} | {str(time):6} | {messages}')
        if "error" in item:
            print("      Error:", item["error"])


def main():
    parser = argparse.ArgumentParser(description="Robot Attack evaluation")
    parser.add_argument("--seeds", type=int, default=0,
                        help="run this many additional random seeds for Case C")
    parser.add_argument("--output", default="outputs/results.json",
                        help="JSON report path")
    args = parser.parse_args()

    if args.seeds < 0:
        parser.error("--seeds must be nonnegative")

    results = run_all()
    print("ALL FOUR CASES (current prototypes)")
    display(results)

    report = {"cases": results}
    if args.seeds:
        trials = test_random_seeds(args.seeds)
        report["case_c_seed_trials"] = trials
        successes = sum(1 for row in trials if row["success"])
        print("\nCASE C RANDOM-SEED STRESS TEST")
        print(f"Successful: {successes}/{len(trials)}")
        display(trials)

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=2)
    print("\nResults saved to", args.output)


if __name__ == "__main__":
    main()
