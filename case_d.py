import random

from simulation.grid import Grid
from simulation.target import Target
from simulation.sensor import TargetSensor
from simulation.engine import SimulationEngine
from simulation.authenticated_messaging import AuthenticatedMessaging
from simulation.case_d_robot import CaseDDefender, ByzantineRobot


def run_case_d(seed=17, verbose=False):
    """Constrained 5-robot/1-Byzantine demonstration, NOT general Case D."""
    grid = Grid(7, 7)
    target = Target(4, 4)
    sensor = TargetSensor(target)
    engine = SimulationEngine()
    network = AuthenticatedMessaging(engine, 0.01)
    engine.set_environment(grid, target)
    engine.set_messaging(network)

    # Randomize which honest robot gets which starting position.
    # Positions are deliberately restricted to distance 2 from the target;
    # a general random-grid Case D explorer is still future work.
    starts = [(2, 4), (4, 6), (6, 4), (4, 2)]
    random.Random(seed).shuffle(starts)
    honest = []
    for i in range(4):
        r = CaseDDefender("R" + str(i + 1), starts[i][0], starts[i][1])
        honest.append(r)
        engine.register_robot(r)
        network.register_robot(r)

    malicious = ByzantineRobot("R5", 1, 1)
    engine.register_robot(malicious)
    network.register_robot(malicious)
    malicious.configure_attacker(network)

    all_ids = [r.robot_id for r in honest] + [malicious.robot_id]
    for r in honest:
        r.configure_defense(
            engine, network,
            [name for name in all_ids if name != r.robot_id],
            grid, sensor
        )

    # R5 lies differently to different receivers (equivocation).
    malicious.send_attack("R1", "TARGET_CLAIM", (1, 7))
    malicious.send_attack("R2", "TARGET_CLAIM", (7, 1))
    malicious.send_attack("R3", "TARGET_CLAIM", (1, 7))
    malicious.send_attack("R4", "TARGET_CLAIM", (7, 1))
    malicious.send_attack("R1", "START_POSITION", (7, 7))
    malicious.send_attack("R2", "START_POSITION", (2, 2))

    for r in honest:
        r.start()
    engine.run()
    defense_time = engine.current_time

    # Intrusion attempted AFTER guarded perimeter is established.
    # A malicious robot can move freely to unoccupied valid cells;
    # the simulator only enforces the physical single-occupancy rule.
    path = [(2, 1), (3, 1), (3, 2), (3, 3), (3, 4)]
    intrusion_blocked = False
    for cell in path:
        try:
            engine.request_move(malicious, cell[0], cell[1])
            engine.run()
        except ValueError:
            intrusion_blocked = True
            break

    guarded_cells = set(target.get_surrounding_positions(grid))
    defender_cells = set(r.get_position() for r in honest)
    surrounded = guarded_cells == defender_cells
    agreed = all(r.accepted_target == (4, 4) for r in honest)
    attacker_reached_neighbor = malicious.get_position() in guarded_cells
    outcome = {
        "surrounded": surrounded,
        "agreed": agreed,
        "intrusion_blocked": intrusion_blocked,
        "attacker_reached_neighbor": attacker_reached_neighbor,
        "defender_moves": sum(r.moves_completed for r in honest),
        "messages": sum(r.messages_sent for r in honest) + malicious.sent,
        "defense_time": defense_time,
        "time_after_attack": engine.current_time,
    }
    if verbose:
        print("CASE D - RESTRICTED BYZANTINE PROTOTYPE")
        for r in honest:
            print(r.robot_id, r.get_position(), r.status,
                  "accepted target:", r.accepted_target)
        print("Malicious:", malicious.get_position())
        for key in outcome:
            print(key + ":", outcome[key])
    return honest, malicious, engine, outcome


if __name__ == "__main__":
    run_case_d(verbose=True)
