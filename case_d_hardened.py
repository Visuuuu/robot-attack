"""Case D experiment with untrusted input validation (restricted scenario)."""
import random

from simulation.grid import Grid
from simulation.target import Target
from simulation.sensor import TargetSensor
from simulation.engine import SimulationEngine
from simulation.authenticated_messaging import AuthenticatedMessaging
from simulation.case_d_robot import ByzantineRobot
from simulation.case_d_hardened import HardenedCaseDDefender


def run_hardened_case_d(seed=17, length=7, breadth=7, target_position=None):
    """Restricted authenticated Case D, configurable dimensions and interior target.

    Deliberately positions four benign robots one step away from the perimeter.
    This is not a general unknown-start exploration solution.
    """
    grid = Grid(length, breadth)
    if target_position is None:
        target_position = ((length + 1) // 2, (breadth + 1) // 2)
    tr, tc = target_position
    if not (3 <= tr <= length - 2 and 3 <= tc <= breadth - 2):
        raise ValueError("Restricted demonstration needs target >=2 cells from edges")
    target = Target(tr, tc)
    engine = SimulationEngine()
    network = AuthenticatedMessaging(engine, 0.01)
    engine.set_environment(grid, target)
    engine.set_messaging(network)
    sensor = TargetSensor(target)

    starts = [(tr - 2, tc), (tr, tc + 2), (tr + 2, tc), (tr, tc - 2)]
    random.Random(seed).shuffle(starts)

    honest = []
    for i in range(4):
        row, col = starts[i]
        robot = HardenedCaseDDefender("R" + str(i + 1), row, col)
        engine.register_robot(robot)
        network.register_robot(robot)
        honest.append(robot)

    attacker_start = next((cell for cell in ((r, c) for r in range(1, length + 1)
                                               for c in range(1, breadth + 1))
                           if cell not in starts and cell != target.get_position()), None)
    attacker = ByzantineRobot("R5", *attacker_start)
    engine.register_robot(attacker)
    network.register_robot(attacker)
    attacker.configure_attacker(network)

    ids = [robot.robot_id for robot in honest] + ["R5"]
    for robot in honest:
        peers = [name for name in ids if name != robot.robot_id]
        robot.configure_defense(engine, network, peers, grid, sensor)

    # Malicious equivocation and deliberately malformed reports.
    attacker.send_attack("R1", "TARGET_CLAIM", (1, 7))
    attacker.send_attack("R2", "TARGET_CLAIM", (7, 1))
    attacker.send_attack("R3", "TARGET_CLAIM", (1, 7))
    attacker.send_attack("R4", "TARGET_CLAIM", (7, 1))
    attacker.send_attack("R1", "TARGET_CLAIM", (999, 999))
    network.send_message(attacker, "R2", "TARGET_CLAIM", {"position": "bad", "clock": 8})
    network.send_message(attacker, "R3", "CELL_GRANT", {"number": "bad", "clock": 9})
    network.send_message(attacker, "R4", "UNRECOGNIZED", {"clock": 10})

    for robot in honest:
        robot.start()
    engine.run()

    expected = set(target.get_surrounding_positions(grid))
    actual = set(robot.get_position() for robot in honest)
    outcome = {
        "surrounded": actual == expected,
        "agreed": all(robot.accepted_target == (tr, tc) for robot in honest),
        "invalid_messages_rejected": sum(robot.rejected_messages for robot in honest),
        "equivocations_detected": sum(robot.equivocations for robot in honest),
        "defense_time": engine.current_time,
        "messages_sent_by_defenders": sum(robot.messages_sent for robot in honest),
        "moves_completed": sum(robot.moves_completed for robot in honest),
        "timeouts": sum(robot.timeouts for robot in honest),
        "move_denials": sum(robot.move_denials for robot in honest),
        "conflicting_grants_deferred": sum(robot.conflicting_grants_deferred for robot in honest),
        "stalled_robots": sum(robot.status == "STALLED" for robot in honest),
    }
    return honest, attacker, engine, outcome


if __name__ == "__main__":
    honest, attacker, engine, outcome = run_hardened_case_d()
    print("CASE D — HARDENED MESSAGE VALIDATION")
    for key in outcome:
        print(key + ":", outcome[key])
