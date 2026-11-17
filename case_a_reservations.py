from simulation.grid import Grid
from simulation.target import Target
from simulation.reservation_robot import ReservationRobot
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging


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


if __name__ == "__main__":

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
