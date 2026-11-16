
from simulation.grid import Grid
from simulation.target import Target
from simulation.robot import Robot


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


if __name__ == "__main__":
    main()
