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

    engine = SimulationEngine()
    messaging = Messaging(engine, 0.01)

    engine.set_messaging(messaging)

    for robot in robots:
        robot.set_target_position(4, 4)
        messaging.register_robot(robot)

    print("ROBOT ATTACK SIMULATION")
    print("=======================")

    print("Grid:", grid.length, "x", grid.breadth)
    print("Target:", target.get_position())

    print("\nSending messages...")

    messaging.send_message(
        "R1", "R2", "HELLO", "Hello R2!"
    )

    messaging.send_message(
        "R3", "R4", "HELLO", "Hello R4!"
    )

    messaging.send_message(
        "R2", "R1", "POSITION_UPDATE", (1, 7)
    )

    engine.run()

    print("\nMESSAGES RECEIVED")

    for robot in robots:
        print(robot.robot_id, "inbox:", len(robot.inbox))


if __name__ == "__main__":
    main()
