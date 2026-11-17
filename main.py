
from simulation.grid import Grid
from simulation.target import Target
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


if __name__ == "__main__":
    main()
