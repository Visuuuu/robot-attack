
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

    # Starting locations are known in Case A
    start_positions = {
        "R1": (1, 1),
        "R2": (1, 7),
        "R3": (7, 1),
        "R4": (7, 7)
    }

    print("ROBOT ATTACK - CASE A")
    print("=====================")
    print("Grid:", grid.length, "x", grid.breadth)
    print("Target:", target.get_position())

    for robot in robots:

        # Give each robot its own copy of initial knowledge
        robot.set_target_position(4, 4)
        robot.set_known_start_positions(start_positions)

        # Each robot independently calculates the assignment
        robot.calculate_my_assignment(grid)

    print("\nFINAL POSITION ASSIGNMENTS")
    print("--------------------------")

    for robot in robots:
        print(
            robot.robot_id,
            "starts at",
            robot.get_position(),
            "and is assigned to",
            robot.assigned_position
        )

    print("\nChecking agreement...")

    all_agree = True

    for robot in robots:
        if robot.assignment_map != robot1.assignment_map:
            all_agree = False

    if all_agree:
        print("All robots calculated the same assignment.")
    else:
        print("Assignment disagreement detected!")


if __name__ == "__main__":
    main()
