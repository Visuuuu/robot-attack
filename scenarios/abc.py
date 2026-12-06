"""Consolidated scenarios.abc implementation; protocol definitions retained from the course release."""


# ---- token_baseline ----
from simulation.world import Grid
from simulation.world import Target
from simulation.robot import Robot
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging


def main():

    grid = Grid(7, 7)
    target = Target(4, 4)

    robots = [
        Robot("R1", 1, 1),
        Robot("R2", 1, 7),
        Robot("R3", 7, 1),
        Robot("R4", 7, 7)
    ]

    start_positions = {
        "R1": (1, 1),
        "R2": (1, 7),
        "R3": (7, 1),
        "R4": (7, 7)
    }

    engine = SimulationEngine()
    messaging = Messaging(engine, 0.01)

    engine.set_environment(grid, target)
    engine.set_messaging(messaging)

    print("ROBOT ATTACK - COMPLETE CASE A")
    print("==============================")

    # Set up each robot
    for i in range(len(robots)):

        robot = robots[i]

        messaging.register_robot(robot)
        engine.register_robot(robot)

        robot.set_messaging(messaging)
        robot.set_target_position(4, 4)
        robot.set_known_start_positions(start_positions)

        robot.calculate_my_assignment(grid)

        # Create the circular token order
        next_index = (i + 1) % len(robots)
        next_robot_id = robots[next_index].robot_id

        robot.enable_auto_movement(
            engine,
            next_robot_id,
            len(robots)
        )

        print(
            robot.robot_id,
            "assigned to",
            robot.assigned_position
        )

    # R1 initially receives the single token
    robots[0].has_token = True

    print("\nStarting automatic movement...")

    # Start the first robot's turn
    robots[0].take_turn()

    # The engine processes movements and messages
    engine.run()

    print("\nFINAL RESULTS")
    print("=============")

    total_moves = 0
    all_completed = True

    for robot in robots:

        print(
            robot.robot_id,
            "Position:",
            robot.get_position(),
            "Status:",
            robot.status,
            "Moves:",
            robot.moves_completed
        )

        total_moves += robot.moves_completed

        if robot.status != "COMPLETED":
            all_completed = False

    print("\nTotal movements:", total_moves)
    print("Completion time:", round(engine.current_time, 2))

    required_positions = target.get_surrounding_positions(grid)

    occupied_positions = []

    for robot in robots:
        occupied_positions.append(robot.get_position())

    surrounded = True

    for position in required_positions:
        if position not in occupied_positions:
            surrounded = False

    if all_completed and surrounded:
        print("SUCCESS: Target is surrounded!")
    else:
        print("FAILED: Target is not fully surrounded.")


def cli_token_baseline():
    main()


# ---- case_a_reservations ----
from simulation.robot import ReservationRobot


def run_case_a():

    grid = Grid(7, 7)
    target = Target(4, 4)

    positions = {
        "R1": (1, 1),
        "R2": (1, 7),
        "R3": (7, 1),
        "R4": (7, 7)
    }

    robots = []

    engine = SimulationEngine()
    messaging = Messaging(engine, 0.01)

    engine.set_environment(grid, target)
    engine.set_messaging(messaging)

    # Create and register robots
    for robot_id in positions:

        row, col = positions[robot_id]

        robot = ReservationRobot(
            robot_id, row, col
        )

        robot.set_target_position(4, 4)
        robot.set_known_start_positions(positions)
        robot.calculate_my_assignment(grid)

        engine.register_robot(robot)
        messaging.register_robot(robot)

        robots.append(robot)

    # Configure each robot's communication peers
    for robot in robots:

        peers = []

        for other in robots:
            if other.robot_id != robot.robot_id:
                peers.append(other.robot_id)

        robot.configure(
            engine,
            messaging,
            peers
        )

    # Every robot starts independently
    for robot in robots:
        robot.start()

    engine.run()

    return robots, engine, target, grid


def cli_case_a_reservations():

    robots, engine, target, grid = run_case_a()

    print("\nCASE A - DISTRIBUTED RESERVATIONS")

    total_moves = 0
    total_messages = 0

    for robot in robots:
        print(
            robot.robot_id,
            robot.get_position(),
            robot.status
        )

        total_moves += robot.moves_completed
        total_messages += robot.messages_sent

    final_cells = []

    for robot in robots:
        final_cells.append(robot.get_position())

    surrounded = True

    for cell in target.get_surrounding_positions(grid):
        if cell not in final_cells:
            surrounded = False

    print("Surrounded:", surrounded)
    print("Moves:", total_moves)
    print("Messages:", total_messages)
    print("Time:", round(engine.current_time, 3))


# ---- case_b ----
from simulation.world import TargetSensor
from simulation.search import CaseBRobot


def search_area(rows, cols, from_bottom, from_right):
    if from_bottom:
        rows = list(reversed(rows))
    if from_right:
        cols = list(reversed(cols))

    path = []
    for index in range(len(rows)):
        current_cols = cols
        if index % 2 == 1:
            current_cols = list(reversed(cols))

        for col in current_cols:
            path.append((rows[index], col))
    return path


def run_case_b():
    grid = Grid(7, 7)
    target = Target(4, 4)
    sensor = TargetSensor(target)

    positions = {
        "R1": (1, 1),
        "R2": (1, 7),
        "R3": (7, 1),
        "R4": (7, 7)
    }

    mid_row = grid.length // 2
    mid_col = grid.breadth // 2

    top_rows = list(range(1, mid_row + 1))
    bottom_rows = list(range(mid_row + 1, grid.length + 1))
    left_cols = list(range(1, mid_col + 1))
    right_cols = list(range(mid_col + 1, grid.breadth + 1))

    routes = {
        "R1": search_area(top_rows, left_cols, False, False),
        "R2": search_area(top_rows, right_cols, False, True),
        "R3": search_area(bottom_rows, left_cols, True, False),
        "R4": search_area(bottom_rows, right_cols, True, True)
    }

    engine = SimulationEngine()
    messaging = Messaging(engine, 0.01)
    engine.set_environment(grid, target)
    engine.set_messaging(messaging)

    robots = []
    for robot_id in positions:
        row, col = positions[robot_id]
        robot = CaseBRobot(robot_id, row, col)
        robot.set_known_start_positions(positions)
        robot.configure_search(sensor, grid, routes[robot_id])
        engine.register_robot(robot)
        messaging.register_robot(robot)
        robots.append(robot)

    for robot in robots:
        peers = []
        for other in robots:
            if other.robot_id != robot.robot_id:
                peers.append(other.robot_id)
        robot.configure(engine, messaging, peers)

    for robot in robots:
        robot.start()

    engine.run()
    return robots, engine, grid, target


def cli_case_b():
    robots, engine, grid, target = run_case_b()

    print("CASE B: TARGET UNKNOWN AT START")
    for robot in robots:
        print(robot.robot_id, robot.get_position(), robot.status,
              "found:", robot.discovery_count, "knows:", robot.target_position,
              "moves:", robot.moves_completed)

    all_positions = []
    messages = 0
    for robot in robots:
        all_positions.append(robot.get_position())
        messages += robot.messages_sent

    success = True
    for cell in target.get_surrounding_positions(grid):
        if cell not in all_positions:
            success = False

    print("Surrounded:", success)
    print("Messages:", messages)
    print("Completion time:", round(engine.current_time, 3))


# ---- case_c ----
import random

from simulation.search import CaseCRobot


def run_case_c(seed=17, grid_size=7):
    grid = Grid(grid_size, grid_size)
    target = Target((grid_size + 1) // 2, (grid_size + 1) // 2)
    sensor = TargetSensor(target)

    # Simulator initializes physical robots randomly. It does NOT share
    # this complete mapping with any robot.
    cells = []
    for row in range(1, grid.length + 1):
        for col in range(1, grid.breadth + 1):
            if (row, col) != target.get_position():
                cells.append((row, col))
    positions = random.Random(seed).sample(cells, 4)
    ids = ["R1", "R2", "R3", "R4"]

    mid_row = grid.length // 2
    mid_col = grid.breadth // 2
    top_rows = list(range(1, mid_row + 1))
    bottom_rows = list(range(mid_row + 1, grid.length + 1))
    left_cols = list(range(1, mid_col + 1))
    right_cols = list(range(mid_col + 1, grid.breadth + 1))

    routes = [
        search_area(top_rows, left_cols, False, False),
        search_area(top_rows, right_cols, False, True),
        search_area(bottom_rows, left_cols, True, False),
        search_area(bottom_rows, right_cols, True, True)
    ]

    engine = SimulationEngine()
    messaging = Messaging(engine, 0.01)
    engine.set_environment(grid, target)
    engine.set_messaging(messaging)

    robots = []
    for index in range(4):
        row, col = positions[index]
        robot = CaseCRobot(ids[index], row, col)
        robot.configure_search(sensor, grid, routes[index])
        engine.register_robot(robot)
        messaging.register_robot(robot)
        robots.append(robot)

    for robot in robots:
        peers = [name for name in ids if name != robot.robot_id]
        robot.configure(engine, messaging, peers)

    for robot in robots:
        robot.start()

    engine.run()
    return robots, engine, grid, target


def cli_case_c():
    robots, engine, grid, target = run_case_c()
    print("CASE C - RANDOM INITIAL LOCATIONS")
    for robot in robots:
        print(robot.robot_id, "initial:", robot.known_start_positions[robot.robot_id],
              "final:", robot.get_position(), "status:", robot.status,
              "target learned:", robot.target_position)
    surrounded = set(target.get_surrounding_positions(grid)) == set(
        robot.get_position() for robot in robots
    )
    print("Surrounded:", surrounded)
    print("Moves:", sum(robot.moves_completed for robot in robots))
    print("Messages:", sum(robot.messages_sent for robot in robots))
    print("Completion time:", round(engine.current_time, 3))


# ---- case_abc_configurable ----
# Shared configurable A/B/C mode; preserve original runners as baselines.
import argparse, contextlib, io, json, random
from scenarios.case_d import AuditedEngine, BoundedLossNetwork
from simulation.byzantine import CourseDefender


def run_configurable_case(case, seed=17, length=7, breadth=7, k=4, target_position=None, starts=None):
    case = case.upper()
    if case not in 'ABC' or len(case)!=1: raise ValueError('Choose A, B or C')
    if type(k) is not int or k<1 or k>=length*breadth: raise ValueError('Invalid robot count')
    grid = Grid(length,breadth)
    cell = tuple(target_position or ((length+1)//2,(breadth+1)//2))
    required = set(grid.get_neighbors(*cell))
    if k<len(required): raise ValueError('Not enough robots to surround target')
    target = Target(*cell)
    pool = [(r,c) for r in range(1,length+1) for c in range(1,breadth+1) if (r,c)!=cell]
    if starts is None:
        if case=='C': starts=random.Random(seed).sample(pool,k)
        else:
            # Fixed known deployment, corners first. Extra cells chosen by
            # deterministic row-major order, independent of robot decisions.
            corners=list(dict.fromkeys([(1,1),(1,breadth),(length,1),(length,breadth)]))
            ordered=[p for p in corners if p in pool]+[p for p in pool if p not in corners]
            starts=ordered[:k]
    starts=[tuple(p) for p in starts]
    if len(starts)!=k or len(set(starts))!=k or any(p not in pool for p in starts): raise ValueError('Invalid starts')
    engine=AuditedEngine(); engine.set_environment(grid,target)
    network=BoundedLossNetwork(engine); engine.set_messaging(network)
    sensor=TargetSensor(target)
    robots=[CourseDefender(f'R{i+1}',*p,0) for i,p in enumerate(starts)]
    names=[r.robot_id for r in robots]
    for r in robots: engine.register_robot(r); network.register_robot(r)
    known=dict(zip(names,starts))
    for r in robots:
        r.setup(engine,network,[n for n in names if n!=r.robot_id],grid,sensor)
        # In A/B all initial positions are known. In C they are learned only
        # by authenticated START messages. No direct simulator occupancy reads.
        if case in ('A','B'):
            r.initial_positions=known.copy()
            r.positions={n:(0,p) for n,p in known.items()}
            for n,p in known.items():r.voter.register_start(n,p)
        # A has prior target knowledge, so no sensor-based discovery is needed.
        if case=='A':r.claims[r.robot_id]=cell; r.sensed=True
        r.MAX_MOVES=max(r.MAX_MOVES,4*length*breadth)
        r.MAX_REQUESTS=max(r.MAX_REQUESTS,8*length*breadth)
        r.MAX_REPLANS=max(r.MAX_REPLANS,8*length*breadth)
    for r in robots:r.start()
    engine.run()
    plans=[r.plan_ballot.decision for r in robots]
    agreed=bool(plans) and plans[0] is not None and all(p==plans[0] for p in plans)
    surrounded=required.issubset({r.get_position() for r in robots})
    safety=not engine.authorization_conflicts and not engine.invalid_certificates
    result={'case':case,'seed':seed,'grid':f'{length}x{breadth}','k':k,
        'success':bool(agreed and surrounded and safety),'agreed':agreed,'surrounded':surrounded,
        'protocol_safety':safety,'authorization_conflicts':engine.authorization_conflicts,
        'invalid_certificates':engine.invalid_certificates,'moves':sum(r.moves_completed for r in robots),
        'messages':sum(r.messages_sent for r in robots),'time':round(engine.current_time,4),
        'stalled':sum(r.status=='STALLED' for r in robots),'acks':sum(r.acks for r in robots),
        'positions':{r.robot_id:r.get_position() for r in robots},'statuses':{r.robot_id:r.status for r in robots}}
    result['status']='PASS' if result['success'] else 'INCOMPLETE'
    return robots,engine,grid,target,result

def cli_case_abc_configurable():
    p=argparse.ArgumentParser();p.add_argument('--case',choices=list('ABC'),required=True)
    p.add_argument('--seed',type=int,default=17);p.add_argument('--rows',type=int,default=7);p.add_argument('--cols',type=int,default=7);p.add_argument('--robots',type=int,default=4)
    a=p.parse_args()
    with contextlib.redirect_stdout(io.StringIO()):
        *_,out=run_configurable_case(a.case,a.seed,a.rows,a.cols,a.robots)
    print(json.dumps(out,indent=2))


if __name__ == '__main__':
    cli_case_abc_configurable()
