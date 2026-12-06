"""Certified restricted Case D experiment: no central robot coordination."""
import random
from simulation.grid import Grid
from simulation.target import Target
from simulation.sensor import TargetSensor
from simulation.engine import SimulationEngine
from simulation.authenticated_messaging import AuthenticatedMessaging
from simulation.authenticated_fault_messaging import AuthenticatedFaultMessaging
from simulation.case_d_robot import ByzantineRobot
from simulation.case_d_certified import CertifiedCaseDDefender


def run_certified_case_d(seed=17, length=7, breadth=7, target_position=None, faults=None):
    grid = Grid(length, breadth)
    if target_position is None:
        target_position = ((length + 1) // 2, (breadth + 1) // 2)
    tr, tc = target_position
    if not (3 <= tr <= length - 2 and 3 <= tc <= breadth - 2):
        raise ValueError("Restricted scenario requires an interior target with margin")
    target = Target(tr, tc)
    engine = SimulationEngine()
    network = AuthenticatedFaultMessaging(engine, 0.01) if faults else AuthenticatedMessaging(engine, 0.01)
    if faults:
        network.duplicate_types.update(faults.get("duplicate_types", ()))
        network.drop_types.update(faults.get("drop_types", ()))
        network.extra_delays.update(faults.get("extra_delays", {}))
    engine.set_environment(grid, target)
    engine.set_messaging(network)
    sensor = TargetSensor(target)
    starts = [(tr-2,tc), (tr,tc+2), (tr+2,tc), (tr,tc-2)]
    random.Random(seed).shuffle(starts)
    honest = []
    for i, (r,c) in enumerate(starts, start=1):
        robot = CertifiedCaseDDefender(f"R{i}", r, c)
        engine.register_robot(robot)
        network.register_robot(robot)
        honest.append(robot)
    attacker_start = next((p for p in ((r,c) for r in range(1,length+1)
        for c in range(1,breadth+1)) if p not in starts and p != (tr,tc)))
    attacker = ByzantineRobot("R5", *attacker_start)
    engine.register_robot(attacker)
    network.register_robot(attacker)
    attacker.configure_attacker(network)
    names = [r.robot_id for r in honest] + ["R5"]
    for robot in honest:
        robot.configure_defense(engine, network, [n for n in names if n != robot.robot_id], grid, sensor)
    if faults:
        for identity in faults.get("crashed", ()):
            network.crash(identity)
    # Byzantine tries fake target claims and voting for a bogus location.
    for receiver in [r.robot_id for r in honest]:
        attacker.send_attack(receiver, "TARGET_CLAIM", (1,1))
        for kind in ("BFT_PREPARE", "BFT_COMMIT"):
            network.send_message(attacker, receiver, kind,
                {"clock": 11, "topic": "target", "epoch": 0, "value": (1,1)})
    for robot in honest:
        robot.start()
    engine.run()
    expected = set(target.get_surrounding_positions(grid))
    results = {
        "surrounded": {r.get_position() for r in honest} == expected,
        "agreement": all(r.accepted_target == (tr,tc) for r in honest),
        "certified": all(r.certified_target is not None for r in honest),
        "quorum": len(honest[0].target_ballot.decision_certificate or ()),
        "consistent_certificates": len({r.certified_target[0] for r in honest if r.certified_target}) <= 1,
        "move_denials": sum(r.move_denials for r in honest),
        "stalled": sum(r.status == "STALLED" for r in honest),
        "time": engine.current_time,
        "messages": sum(r.messages_sent for r in honest),
        "scope": "restricted 5 robots, one Byzantine, guarded starts, eventual delivery",
    }
    return honest, attacker, engine, results


if __name__ == "__main__":
    robots, attacker, engine, results = run_certified_case_d()
    print("CASE D CERTIFIED EXPERIMENT")
    for key, value in results.items():
        print(f"{key}: {value}")
