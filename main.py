
from simulation.grid import Grid
from simulation.target import Target
from simulation.robot import Robot
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging


def main():

    grid = Grid(7, 7)
    target = Target(4, 4)

    robot1 = Robot("R1", 1, 1)
    robot2 = Robot("R2", 1, 7)
    robot3 = Robot("R3", 7, 1)
    robot4 = Robot("R4", 7, 7)

    robots = [robot1, robot2, robot3, robot4]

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

    print("ROBOT ATTACK - CASE A")
    print("=====================")

    for robot in robots:

        messaging.register_robot(robot)
        engine.register_robot(robot)

        robot.set_messaging(messaging)
        robot.set_target_position(4, 4)
        robot.set_known_start_positions(start_positions)

        robot.calculate_my_assignment(grid)

        print(
            robot.robot_id,
            "assigned to",
            robot.assigned_position
        )

    # Give the first token to R1
    robot1.has_token = True

    print("\nR1 starts with the token")

    # R1 moves one cell, then passes token to R2
    robot1.start_move(engine, "R2")

    engine.run()

    print("\nFINAL ROBOT POSITIONS")

    for robot in robots:
        print(
            robot.robot_id,
            robot.get_position(),
            "Token:",
            robot.has_token
        )

    print("\nSimulation time:", engine.current_time)


if __name__ == "__main__":
    main()
