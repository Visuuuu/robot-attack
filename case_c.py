import random

from simulation.grid import Grid
from simulation.target import Target
from simulation.sensor import TargetSensor
from simulation.case_c_robot import CaseCRobot
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging
from case_b import search_area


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


if __name__ == "__main__":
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
