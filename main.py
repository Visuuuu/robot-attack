
from simulation.grid import Grid
from simulation.target import Target


def main():

    # Create a 7 x 7 grid
    grid = Grid(7, 7)

    # Place the target at (4, 4)
    target = Target(4, 4)

    print("ROBOT ATTACK SIMULATION")
    print("-----------------------")

    print("Grid size:", grid.length, "x", grid.breadth)

    print("Target position:", target.get_position())

    positions = target.get_surrounding_positions(grid)

    print("Required surrounding positions:")

    for position in positions:
        print(position)

    print("Number of required positions:", len(positions))


if __name__ == "__main__":
    main()
