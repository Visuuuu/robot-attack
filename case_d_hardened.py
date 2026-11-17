"""Case D experiment with untrusted input validation (restricted scenario)."""
import random

from simulation.grid import Grid
from simulation.target import Target
from simulation.sensor import TargetSensor
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging
from simulation.case_d_robot import ByzantineRobot
from simulation.case_d_hardened import HardenedCaseDDefender


def run_hardened_case_d(seed=17):
    grid = Grid(7, 7)
    target = Target(4, 4)
    engine = SimulationEngine()
    network = Messaging(engine, 0.01)
    engine.set_environment(grid, target)
    engine.set_messaging(network)
    sensor = TargetSensor(target)

    starts = [(2, 4), (4, 6), (6, 4), (4, 2)]
    random.Random(seed).shuffle(starts)

    honest = []
    for i in range(4):
        row, col = starts[i]
        robot = HardenedCaseDDefender("R" + str(i + 1), row, col)
        engine.register_robot(robot)
        network.register_robot(robot)
        honest.append(robot)

    attacker = ByzantineRobot("R5", 1, 1)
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
    network.send_message("R5", "R2", "TARGET_CLAIM", {"position": "bad", "clock": 8})
    network.send_message("R5", "R3", "CELL_GRANT", {"number": "bad", "clock": 9})
    network.send_message("R5", "R4", "UNRECOGNIZED", {"clock": 10})

    for robot in honest:
        robot.start()
    engine.run()

    expected = set(target.get_surrounding_positions(grid))
    actual = set(robot.get_position() for robot in honest)
    outcome = {
        "surrounded": actual == expected,
        "agreed": all(robot.accepted_target == (4, 4) for robot in honest),
        "invalid_messages_rejected": sum(robot.rejected_messages for robot in honest),
        "equivocations_detected": sum(robot.equivocations for robot in honest),
        "defense_time": engine.current_time,
        "messages_sent_by_defenders": sum(robot.messages_sent for robot in honest),
    }
    return honest, attacker, engine, outcome


if __name__ == "__main__":
    honest, attacker, engine, outcome = run_hardened_case_d()
    print("CASE D — HARDENED MESSAGE VALIDATION")
    for key in outcome:
        print(key + ":", outcome[key])
