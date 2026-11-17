from simulation.grid import Grid
from simulation.target import Target
from simulation.sensor import TargetSensor
from simulation.case_b_robot import CaseBRobot
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging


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


if __name__ == "__main__":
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
