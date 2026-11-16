from simulation.grid import Grid
from simulation.target import Target
from simulation.robot import Robot
from simulation.engine import SimulationEngine


def main():

    grid = Grid(7, 7)
    target = Target(4, 4)

    robot1 = Robot("R1", 1, 1)
    robot2 = Robot("R2", 1, 7)
    robot3 = Robot("R3", 7, 1)
    robot4 = Robot("R4", 7, 7)

    robots = [robot1, robot2, robot3, robot4]

    print("ROBOT ATTACK SIMULATION")
    print("=======================")

    print("Grid:", grid.length, "x", grid.breadth)
    print("Target:", target.get_position())

    print("\nROBOT INFORMATION")
    print("-----------------------")

    for robot in robots:
        robot.set_target_position(4, 4)
        robot.show_info()

    # Create simulation engine
    engine = SimulationEngine()

    # Schedule example events
    engine.schedule_event(
        1, "TEST_EVENT", "Event at time 1"
    )

    engine.schedule_event(
        0.01, "TEST_EVENT", "Event at time 0.01"
    )

    engine.schedule_event(
        2, "TEST_EVENT", "Event at time 2"
    )

    # Process events
    engine.run()


if __name__ == "__main__":
    main()
